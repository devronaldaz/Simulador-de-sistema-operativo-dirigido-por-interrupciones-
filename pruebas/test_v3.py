"""Versión 3: procesos, scheduler y dispatcher, interrupciones y MMU (los datos que muestra el visor)."""
import json
import unittest

from simulador import Simulador, desde_dict, resumen
from simulador.modelos import TipoInt
from utilidades import correr


def detalles(sim, clave):
    return [(p, p.detalle[clave]) for p in sim.bitacora.pasos if p.detalle and clave in p.detalle]


class DemoCentral(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sim, cls.res = correr("d1_demo_central.json")

    def test_recorre_el_ciclo_completo_sin_reemplazos(self):
        usadas = {p.transicion["id"] for p in self.sim.bitacora.pasos if p.transicion}
        self.assertEqual(usadas, {"T1", "T2", "T3", "T4", "T5", "T7", "T8"})
        self.assertEqual((self.res["ticks"], self.res["fallos_pagina"], self.res["reemplazos"]), (17, 1, 0))
        self.assertEqual(self.res["invariantes"], ["OK"])

    def test_solo_usa_interrupciones_principales(self):
        usadas = {t for t, n in self.res["por_tipo"].items() if n}
        self.assertEqual(usadas, {"TIMER", "ES_DMA", "SYSCALL", "FALLO_PAG"})

    def test_muestra_los_cinco_momentos(self):
        vistos = {m["n"] for p in self.sim.bitacora.pasos for m in p.vista["momentos"]}
        self.assertEqual(vistos, {1, 2, 3, 4, 5})

    def test_los_tres_procesos_pasan_por_zombie(self):
        zombies = [p.transicion["pid"] for p in self.sim.bitacora.pasos if p.transicion and p.transicion["id"] == "T7"]
        self.assertEqual(sorted(zombies), ["P1", "P2", "P3"])

    def test_un_zombie_no_espera_a_los_demas(self):
        sim = Simulador(desde_dict({"config": {"planificador": "FCFS", "marcos": 6, "politica_zombie": "recolector"},
                                    "procesos": [{"pid": "P1", "burst": 3}, {"pid": "P2", "burst": 10}]})).ejecutar()
        cuando = {(t["pid"], t["id"]): p.tick for p in sim.bitacora.pasos if (t := p.transicion)}
        self.assertEqual((cuando["P1", "T7"], cuando["P1", "T8"]), (3, 4))      # 1 tick por defecto
        self.assertGreater(cuando["P2", "T7"], cuando["P1", "T8"])


class SchedulerYDispatcher(unittest.TestCase):
    def test_cada_decision_va_seguida_de_su_despacho(self):
        sim, _ = correr("d1_demo_central.json")
        decisiones, despachos = detalles(sim, "decision"), detalles(sim, "despacho")
        self.assertEqual(len(decisiones), len(despachos))
        for (paso, dec), (siguiente, des) in zip(decisiones, despachos):
            self.assertEqual(siguiente.paso, paso.paso + 1)
            self.assertEqual(dec["elegido"], des["entra"]["pid"])

    def test_el_dispatcher_muestra_quien_sale_y_quien_entra(self):
        sim, _ = correr("d1_demo_central.json")
        despachos = [d for _, d in detalles(sim, "despacho")]
        self.assertIsNone(despachos[0]["sale"])                                   # primer despacho: nadie sale
        p3 = next(d for d in despachos if d["sale"] and d["sale"]["estado"] == "LISTO")
        self.assertEqual((p3["sale"]["pid"], p3["sale"]["pc"], p3["sale"]["guarda"]), ("P3", 3, True))
        self.assertEqual((p3["entra"]["pid"], p3["entra"]["pc"]), ("P1", 2))
        self.assertTrue(all(not d["sale"]["guarda"] for d in despachos[1:] if d["sale"]["estado"] == "ZOMBIE"))

    def test_los_candidatos_muestran_lo_que_se_compara(self):
        esperado = {"p1_fcfs_diapositiva.json": {"pid"}, "p2_sjf_diapositiva.json": {"pid", "rafaga"},
                    "p3_prioridad_inversa_cpu.json": {"pid", "prioridad"}}
        for archivo, campos in esperado.items():
            sim, _ = correr(archivo)
            for _, dec in detalles(sim, "decision"):
                self.assertTrue(all(set(c) == campos for c in dec["candidatos"]), archivo)

    def test_una_decision_puede_tener_varios_momentos(self):
        """Antes solo se guardaba el último y tapaba a los demás."""
        sim = Simulador(desde_dict({"config": {"planificador": "FCFS"}, "procesos": [
            {"pid": "A", "burst": 2}, {"pid": "B", "burst": 2}]})).ejecutar()
        primera = detalles(sim, "decision")[0]
        self.assertEqual([m["n"] for m in primera[1]["momentos"]], [4, 4])
        self.assertIn("Momentos de planificación 4 · se creó A; 4 · se creó B", primera[0].causa)


class MMU(unittest.TestCase):
    def test_reproduce_la_guia_del_profesor(self):
        sim, r = correr("g1_mmu_guia_profesor.json")
        t = next(p.vista["traduccion"] for p in sim.bitacora.pasos
                 if p.vista["traduccion"] and p.vista["traduccion"]["va"] == 0x1A3FF)
        self.assertEqual((t["pagina"], t["desplazamiento"], t["marco"], t["pa"], t["resultado"]),
                         (0x1A, 0x3FF, 0x0B, 0x0B3FF, "ok"))
        tabla = next(p.vista["tablas"]["P1"] for p in sim.bitacora.pasos if p.vista["traduccion"] == t)
        self.assertEqual({f["pagina"]: f["marco"] for f in tabla}, {0x18: 0x09, 0x19: 0x0A, 0x1A: 0x0B, 0x1B: 0x0C})
        self.assertEqual((r["fallos_pagina"], r["reemplazos"]), (4, 0))

    def test_recorrido_completo_del_fallo_de_pagina(self):
        sim, _ = correr("d1_demo_central.json")
        etapas = detalles(sim, "fallo")
        self.assertEqual([e["etapa"] for _, e in etapas], ["detectado", "marco", "irq", "tabla"])
        self.assertEqual({(e["pid"], e["pagina"]) for _, e in etapas}, {("P1", 1)})
        reintento = next(p.vista["traduccion"] for p in sim.bitacora.pasos[etapas[-1][0].paso:]
                         if p.vista["traduccion"]["reintento"])
        self.assertEqual((reintento["pid"], reintento["va"], reintento["resultado"]), ("P1", 4660, "ok"))

    def test_direccion_fuera_del_proceso(self):
        sim = Simulador(desde_dict({"procesos": [
            {"pid": "P1", "tamano": 4096, "guion": ["cpu:0", "cpu:@9000", "exit:0"]}]})).ejecutar()
        t = sim.bitacora.pasos[-1].vista["traduccion"]
        self.assertEqual((t["resultado"], t["va"], t["pa"]), ("proteccion", 9000, None))
        self.assertEqual(resumen(sim)["por_tipo"]["PROTECCION"], 1)

    def test_los_procesos_de_la_tabla_tienen_offset(self):
        """Antes siempre era 0 y la MMU no mostraba nada interesante."""
        for tamano, tam in ((None, 4096), (9000, 4096), (3, 4096), (100, 16)):
            p = {"pid": "P1", "burst": 12, **({"tamano": tamano} if tamano else {})}
            sim = Simulador(desde_dict({"config": {"tamano_marco": tam, "marcos": 9}, "procesos": [p]})).ejecutar()
            vistas = {paso.vista["traduccion"]["va"] for paso in sim.bitacora.pasos if paso.vista["traduccion"]}
            self.assertTrue(resumen(sim)["completo"])
            self.assertEqual(resumen(sim)["por_tipo"]["PROTECCION"], 0)
            self.assertTrue(all(va < (tamano or tam) for va in vistas), vistas)
            self.assertTrue(any(va % tam for va in vistas), vistas)

    def test_el_tamano_de_pagina_es_potencia_de_2(self):
        for tam in (16, 256, 4096, 65536):
            sim = Simulador(desde_dict({"config": {"tamano_marco": tam}, "procesos": [{"pid": "P1", "burst": 2}]})).ejecutar()
            self.assertTrue(resumen(sim)["completo"])


class Traza(unittest.TestCase):
    def test_trae_todo_lo_que_usa_el_visor(self):
        sim, r = correr("i1_todas_las_interrupciones.json")
        datos = json.loads(json.dumps(sim.bitacora.como_dict(r)))
        self.assertEqual({v["tipo"] for v in datos["vectores"]}, {t.value for t in TipoInt})
        self.assertEqual({v["tipo"] for v in datos["vectores"] if v["principal"]},
                         {"TIMER", "ES_DMA", "SYSCALL", "SENAL", "FALLO_PAG"})
        self.assertEqual(set(datos["paginas"]), set(datos["procesos"]))
        for p in datos["pasos"]:
            if p["tipo_paso"] == "INT":
                self.assertIn("interrupcion", p["detalle"])


if __name__ == "__main__":
    unittest.main()
