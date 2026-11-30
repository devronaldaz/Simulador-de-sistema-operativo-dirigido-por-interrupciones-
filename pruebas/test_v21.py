"""Versión 2.1: LIFO, mediano plazo, varias CPU, IMR y los errores corregidos en el motor."""
import unittest

from simulador import Simulador, desde_dict, resumen
from simulador.modelos import TipoInt
from utilidades import correr


def simular(config=None, procesos=None, eventos=None):
    sim = Simulador(desde_dict({"config": config or {}, "procesos": procesos,
                                "eventos_externos": eventos or []})).ejecutar()
    return sim, resumen(sim)


def transiciones(sim, *ids):
    return [(p.transicion["id"], p.transicion["pid"]) for p in sim.bitacora.pasos
            if p.transicion and (not ids or p.transicion["id"] in ids)]


def causas(sim):
    return [p.causa for p in sim.bitacora.pasos]


class LIFO(unittest.TestCase):
    def test_orden_de_despacho(self):
        sim, r = correr("p9_lifo.json")
        # P1 llega solo; al terminar (t=5) esperan P2, P3 y P4: sale primero el último que llegó.
        self.assertEqual([pid for _, pid in transiciones(sim, "T2")], ["P1", "P4", "P3", "P2"])
        self.assertEqual([m["espera"] for m in r["metricas"]], [0, 10, 7, 2])
        self.assertEqual(r["expropiaciones"] + r["expropiaciones_por_llegada"], 0)

    def test_con_prioridad_manda_la_prioridad(self):
        procesos = [{"pid": pid, "llegada": llegada, "burst": 3, "prioridad": prioridad}
                    for pid, llegada, prioridad in (("A", 0, 1), ("B", 1, 1), ("C", 1, 2), ("D", 2, 1))]
        sim, _ = simular({"planificador": "LIFO", "prioridad": "fija", "marcos": 4}, procesos)
        self.assertEqual([pid for _, pid in transiciones(sim, "T2")], ["A", "D", "B", "C"])


class MedianoPlazo(unittest.TestCase):
    def test_reduce_la_hiperpaginacion(self):
        _, sin = correr("p10_mediano_hiperpaginacion.json", mediano_plazo="off")
        sim, con = correr("p10_mediano_hiperpaginacion.json")
        self.assertEqual((sin["fallos_pagina"], sin["ticks"], sin["suspensiones"]), (32, 63, 0))
        self.assertEqual((con["fallos_pagina"], con["ticks"]), (9, 55))
        self.assertGreater(con["uso_cpu"], sin["uso_cpu"])
        self.assertEqual(con["suspensiones"], con["reanudaciones"])
        self.assertTrue(any("supera los 3 marcos" in c for c in causas(sim)))

    def test_saca_a_un_bloqueado_para_admitir_a_otro(self):
        _, sin = correr("p11_mediano_admision.json", mediano_plazo="off")
        sim, con = correr("p11_mediano_admision.json")
        self.assertEqual(transiciones(sim, "T10", "T11", "T12", "T13"),
                         [("T11", "P1"), ("T12", "P1"), ("T13", "P1")])
        respuesta = [next(m for m in r["metricas"] if m["pid"] == "P3")["respuesta"] for r in (sin, con)]
        self.assertLess(respuesta[1], respuesta[0])        # P3 entra antes gracias a la suspensión
        self.assertEqual(con["invariantes"], ["OK"])

    def test_el_suspendido_no_ocupa_memoria(self):
        for archivo, pid in (("p11_mediano_admision.json", "P1"), ("p10_mediano_hiperpaginacion.json", "P3")):
            sim, _ = correr(archivo)
            fuera = [f for f in sim.bitacora.instantaneas if f["estados"][pid].startswith("SUSPENDIDO")]
            self.assertTrue(fuera)
            for foto in fuera:
                self.assertNotIn(pid, [f["proceso"] for f in foto["mapa"]], f"{archivo}, t={foto['tick']}")
                self.assertIn(pid, foto["suspendidos"])

    def test_kill_a_un_suspendido_se_entrega_al_volver(self):
        procesos = [{"pid": "P1", "tamano": 12288, "guion": ["cpu:0", "read:0", "cpu:1", "cpu:2", "exit:2"]},
                    {"pid": "P2", "burst": 9, "tamano": 12288},
                    {"pid": "P3", "llegada": 3, "burst": 4, "tamano": 8192}]
        config = {"planificador": "RR", "quantum": 3, "mmu": "contigua", "memoria_total": 32768,
                  "memoria_so": 8192, "latencia_read": 10, "mediano_plazo": "on"}
        sim, r = simular(config, procesos, [{"tick": 5, "tipo": "KILL", "pid": "P1"}])
        self.assertTrue(any("P1 está en SUSPENDIDO_BLOQUEADO" in c for c in causas(sim)))
        self.assertIn("SIGKILL", sim.procesos.pcb("P1").motivo_fin)
        self.assertTrue(r["completo"])

    def test_apagado_por_defecto(self):
        _, r = correr("s8_hiperpaginacion.json")
        self.assertEqual((r["suspensiones"], r["reanudaciones"]), (0, 0))


class VariasCPU(unittest.TestCase):
    def test_estudio_con_1_2_y_4(self):
        r = {n: correr("c1_varias_cpu.json", cpus=n)[1] for n in (1, 2, 4)}
        self.assertEqual([r[n]["ticks"] for n in r], [52, 27, 16])
        self.assertEqual([r[n]["uso_cpu"] for n in r], [100.0, 96.3, 81.2])
        for n in r:
            self.assertEqual(r[n]["interrupciones_timer"], r[n]["ticks"] * n)      # un timer local por CPU
            self.assertEqual(r[n]["invariantes"], ["OK"])
        self.assertEqual(r[1]["migraciones"], 0)

    def test_cada_proceso_en_una_sola_cpu_y_ninguna_ociosa_con_listos(self):
        sim, _ = correr("c1_varias_cpu.json", cpus=4)
        maximo = 0
        for foto in sim.bitacora.instantaneas:
            en_cpu = [c["pid"] for c in foto["cpus"] if c["pid"]]
            self.assertEqual(sorted(en_cpu), sorted(p for p, e in foto["estados"].items() if e == "EJECUTANDO"))
            self.assertFalse(foto["listos"] and len(en_cpu) < 4, f"CPU ociosa con procesos listos en t={foto['tick']}")
            maximo = max(maximo, len(en_cpu))
        self.assertEqual(maximo, 4)

    def test_la_prioridad_expropia_al_peor_de_los_que_ejecutan(self):
        procesos = [{"pid": "A", "burst": 8, "prioridad": 2}, {"pid": "B", "burst": 8, "prioridad": 5},
                    {"pid": "C", "llegada": 2, "burst": 3, "prioridad": 1}]
        sim, r = simular({"planificador": "PRIORIDAD", "cpus": 2, "marcos": 4}, procesos)
        self.assertEqual(transiciones(sim, "T3"), [("T3", "B")])
        self.assertEqual(r["expropiaciones_por_llegada"], 1)


class Interrupciones(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sim, cls.res = correr("i1_todas_las_interrupciones.json")

    def test_aparecen_los_nueve_tipos(self):
        for tipo in TipoInt:
            self.assertGreater(self.res["por_tipo"][tipo.value], 0, tipo.value)
        self.assertEqual(self.res["invariantes"], ["OK"])

    def test_nmi_anidada_con_if_0_y_aunque_haya_mascara(self):
        nmis = [p for p in self.sim.bitacora.pasos if p.int_tipo == "NMI"]
        self.assertEqual([p.tick for p in nmis], [3, 7])
        self.assertTrue(all("anidada" in p.despues for p in nmis))
        self.assertEqual(nmis[1].vista["imr"], ["IRQ14"])

    def test_irq14_enmascarada_espera_y_no_se_pierde(self):
        disco = [p.tick for p in self.sim.bitacora.pasos if p.int_tipo == "ES_DMA"]
        self.assertFalse([t for t in disco if 6 <= t < 12])
        self.assertGreater(disco.count(12), 1)             # al quitar la máscara se atienden las pendientes

    def test_interrupcion_sin_cambio_de_proceso(self):
        self.assertTrue(any("no cambio de contexto" in c for c in causas(self.sim)))     # getpid()
        self.assertGreater(self.res["timer_resultados"]["A"], 0)                         # timer: continúa

    def test_evento_en_t0_no_se_pierde(self):
        _, r = simular(None, [{"pid": "P1", "burst": 3}], [{"tick": 0, "tipo": "NMI"}])
        self.assertEqual(r["por_tipo"]["NMI"], 1)

    def test_dos_nmi_en_el_mismo_tick(self):
        _, r = simular(None, [{"pid": "P1", "burst": 5}], [{"tick": 2, "tipo": "NMI"}] * 2)
        self.assertEqual(r["por_tipo"]["NMI"], 2)


class Memoria(unittest.TestCase):
    def test_fallo_de_tlb_sin_fallo_de_pagina_y_swap_solo_si_m1(self):
        sim, r = correr("m4_tlb_fallo_y_swap.json")
        tlb_sin_fallo = [c for c in causas(sim) if c.startswith("Ejecuta") and "REINTENTO" not in c
                         and "TLB: fallo → tabla de páginas" in c]
        self.assertTrue(tlb_sin_fallo)                     # la página estaba en memoria: no hubo fallo de página
        self.assertGreater(r["memoria"]["tlb_fallos"], r["fallos_pagina"])
        self.assertEqual((r["reemplazos"], r["memoria"]["escrituras_swap"]), (2, 1))

    def test_belady_referencia_por_referencia(self):
        """Semana 14, diap. 40: con 3 marcos hay 9 fallos y con 4 marcos hay 10 (F = fallo, A = acierto)."""
        for marcos, esperado in ((3, "FFFFFFFAAFFA"), (4, "FFFFAAFFFFFF")):
            sim, _ = correr("s3b_cadena_clasica.json", reemplazo="FIFO", marcos=marcos)
            con_fallo = [p.vista["pcb"]["P"]["pc"] for p in sim.bitacora.pasos if p.int_tipo == "FALLO_PAG"]
            self.assertEqual([i.pagina for i in sim.procesos.pcb("P").guion[:12]], [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5])
            self.assertEqual("".join("F" if pc in con_fallo else "A" for pc in range(12)), esperado)
            self.assertEqual(len(con_fallo), esperado.count("F"))

    def test_todos_los_marcos_con_dma_en_curso(self):
        """Antes: RuntimeError. Ahora el segundo fallo espera a que haya un marco."""
        procesos = [{"pid": p, "guion": ["cpu:1", "cpu:2", "exit:1"]} for p in ("P1", "P2", "P3")]
        sim, r = simular({"marcos": 1, "quantum": 2}, procesos)
        self.assertTrue(r["completo"])
        self.assertTrue(any("no hay ningún marco disponible" in c for c in causas(sim)))

    def test_proceso_que_nunca_cabe_se_rechaza(self):
        """Antes quedaba en NUEVO para siempre y la simulación no terminaba."""
        procesos = [{"pid": "Grande", "burst": 3, "tamano": 99999}, {"pid": "P2", "burst": 3, "tamano": 4096}]
        _, r = simular({"mmu": "contigua", "memoria_total": 32768}, procesos)
        self.assertTrue(r["completo"])
        self.assertEqual([m["rechazado"] for m in r["metricas"]], [True, False])


class ErroresCorregidos(unittest.TestCase):
    def test_worst_time_tambien_corta_en_llamadas_al_sistema(self):
        guion = ["cpu:0", "cpu:0", "syscall:0:getpid", "syscall:0:getpid", "cpu:0", "exit:0"]
        sim, r = simular({"worst_time": 3, "worst_time_modo": "truncar"}, [{"pid": "P1", "guion": guion}])
        self.assertEqual((sim.procesos.pcb("P1").cpu_usado, r["por_tipo"]["WORST_TIME"]), (3, 1))

    def test_rr_con_prioridades_no_cede_a_uno_peor(self):
        """El porqué decía que el próximo era B, pero el planificador volvía a elegir a A."""
        procesos = [{"pid": "A", "burst": 7, "prioridad": 1}, {"pid": "B", "burst": 3, "prioridad": 4}]
        sim, r = simular({"planificador": "RR", "quantum": 2, "prioridad": "fija"}, procesos)
        self.assertEqual([pid for _, pid in transiciones(sim, "T2")], ["A", "B"])
        self.assertEqual((r["expropiaciones"], r["timer_resultados"]["B"]), (0, 0))

    def test_el_porque_de_la_expropiacion_coincide_con_el_elegido(self):
        comprobadas = 0
        for archivo in ("e1_tres_procesos_rr4.json", "p4_rr_prioridades.json", "s1_dos_cpu_bound.json"):
            sim, _ = correr(archivo)
            pasos = sim.bitacora.pasos
            for k, p in enumerate(pasos):
                if p.transicion and p.transicion["id"] == "T3" and "el próximo según" in p.causa:
                    anunciado = p.causa.split("el próximo según")[1].split(" es ")[1].split(")")[0]
                    elegido = next(q.transicion["pid"] for q in pasos[k:]
                                   if q.transicion and q.transicion["id"] == "T2")
                    self.assertEqual(anunciado, elegido, f"{archivo}, paso {p.paso}")
                    comprobadas += 1
        self.assertGreater(comprobadas, 4)

    def test_el_motivo_de_fin_no_lo_tapa_la_recoleccion(self):
        sim, _ = correr("p7_zombie_kill.json")
        self.assertIn("SIGKILL", sim.procesos.pcb("P3").motivo_fin)


if __name__ == "__main__":
    unittest.main()
