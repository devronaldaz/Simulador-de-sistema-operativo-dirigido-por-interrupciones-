"""Robustez: escenarios aleatorios (con semilla fija), entradas inválidas y todos los escenarios de la carpeta.

Para una búsqueda más larga:  python pruebas/test_robustez.py 3000
"""
import json
import random
import sys
import unittest
from pathlib import Path

if __name__ == "__main__":          # al ejecutarlo directamente, la raíz del repositorio no está en la ruta
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from simulador import ErrorEscenario, Simulador, desde_dict, resumen  # noqa: E402
from simulador.config import OPCIONES  # noqa: E402
from utilidades import ESCENARIOS, correr  # noqa: E402

ESCENARIOS_ALEATORIOS = 250


def escenario_aleatorio(semilla: int) -> dict:
    r = random.Random(semilla)
    cfg = {clave: r.choice(sorted(valores)) for clave, valores in OPCIONES.items()}
    cfg.update(quantum=r.randint(1, 5), aging=r.choice([0, 0, 3]), worst_time=r.choice([0, 0, 6, 12]),
               periodo_timer=r.choice([1, 1, 2, 3]), recolector_ticks=r.randint(1, 4), cpus=r.choice([1, 1, 2, 3]),
               grado_multiprogramacion=r.choice([0, 0, 1, 2, 3]), marcos=r.randint(1, 5), marcos_so=r.choice([0, 2]),
               tlb=r.choice([0, 2]), memoria_total=32768, memoria_so=8192, max_ticks=1500,
               pagina_0_residente_al_admitir=r.random() < 0.7, expropiativo=r.choice([None, True, False]))
    procesos = []
    for n in range(r.randint(1, 6)):
        p = {"pid": f"P{n + 1}", "llegada": r.randint(0, 8), "prioridad": r.randint(0, 5)}
        if r.random() < 0.4:
            p.update(burst=r.randint(1, 14), tamano=r.choice([4096, 8192, 12288, 20000, 30000]))
            if p["burst"] > 2 and r.random() < 0.4:
                p["es"] = [r.randint(1, p["burst"] - 1)]
        else:
            guion = [f"{r.choice(['cpu', 'cpu', 'write', 'read'])}:{r.randint(0, 3)}" if r.random() < 0.9
                     else "syscall:0:getpid" for _ in range(r.randint(0, 12))]
            p["guion"] = guion + [r.choice(["exit:0", "exit:1", "div0:0"])]
        procesos.append(p)
    eventos = []
    for _ in range(r.randint(0, 3)):
        evento = {"tick": r.randint(0, 20), "tipo": r.choice(["NMI", "KILL"])}
        if evento["tipo"] == "KILL":
            evento["pid"] = r.choice(procesos)["pid"]
        eventos.append(evento)
    if r.random() < 0.2:
        inicio = r.randint(0, 8)
        eventos += [{"tick": inicio, "tipo": "MASCARA"}, {"tick": inicio + r.randint(1, 8), "tipo": "DESMASCARA"}]
    return {"nombre": f"aleatorio {semilla}", "config": cfg, "procesos": procesos, "eventos_externos": eventos}


def problemas(datos: dict) -> list[str]:
    """Corre el escenario y devuelve todo lo que esté mal (lista vacía = correcto)."""
    sim = Simulador(desde_dict(datos)).ejecutar()
    res, cfg, errores = resumen(sim), sim.config, []
    if res["invariantes"] != ["OK"]:
        errores += res["invariantes"]
    if not res["completo"]:
        return errores + ["la simulación no termina"]
    if cfg.mmu == "paginada":
        if any(m.pid for m in sim.memoria.marcos) or sim.memoria.espera_marco:
            errores.append("quedan marcos ocupados o pedidos en espera al final")
    elif any(r.dueño not in (None, "SO") for r in sim.memoria.regiones):
        errores.append("quedan regiones ocupadas al final")
    if sim.disco.peticiones:
        errores.append("quedan operaciones de disco al final")
    if res["suspensiones"] != res["reanudaciones"]:
        errores.append("hay suspendidos que nunca volvieron")
    for p in sim.procesos.pcbs:
        if sum(p.tiempo_en_estado.values()) > sim.tick - p.llegada:
            errores.append(f"{p.pid}: los tiempos por estado no cuadran")
        if cfg.worst_time and cfg.worst_time_modo == "truncar" and p.cpu_usado > cfg.worst_time:
            errores.append(f"{p.pid}: superó el worst time")
    for foto in sim.bitacora.instantaneas:
        if foto["listos"] and any(c["pid"] is None for c in foto["cpus"]):
            errores.append(f"t={foto['tick']}: CPU ociosa con procesos listos")
            break
    esperadas = sum(e["tipo"] == "NMI" and e["tick"] <= sim.tick for e in datos["eventos_externos"])
    if res["por_tipo"]["NMI"] != esperadas:
        errores.append(f"NMI: {res['por_tipo']['NMI']} atendidas de {esperadas}")
    return errores


class EscenariosAleatorios(unittest.TestCase):
    def test_ninguno_falla(self):
        for semilla in range(ESCENARIOS_ALEATORIOS):
            datos = escenario_aleatorio(semilla)
            with self.subTest(semilla=semilla):
                self.assertEqual(problemas(datos), [])


class EscenariosIncluidos(unittest.TestCase):
    def test_todos_terminan_y_cuadran(self):
        archivos = sorted(ESCENARIOS.glob("*.json"))
        self.assertGreaterEqual(len(archivos), 23)
        for ruta in archivos:
            with self.subTest(escenario=ruta.name):
                datos = json.loads(ruta.read_text(encoding="utf-8"))
                datos.setdefault("eventos_externos", [])
                self.assertEqual(problemas(datos), [])

    def test_todos_con_cada_algoritmo_y_con_2_cpu(self):
        for ruta in sorted(ESCENARIOS.glob("*.json")):
            if ruta.name.startswith("s6_"):        # 1000 instrucciones: se prueba aparte
                continue
            for algoritmo in sorted(OPCIONES["planificador"]):
                for cpus in (1, 2):
                    with self.subTest(escenario=ruta.name, algoritmo=algoritmo, cpus=cpus):
                        _, r = correr(ruta.name, planificador=algoritmo, cpus=cpus)
                        self.assertTrue(r["completo"])
                        self.assertEqual(r["invariantes"], ["OK"])

    def test_la_traza_se_puede_exportar(self):
        sim, r = correr("i1_todas_las_interrupciones.json", cpus=2, mediano_plazo="on")
        datos = json.loads(json.dumps(sim.bitacora.como_dict(r)))
        self.assertEqual(len(datos["pasos"]), r["pasos"])
        self.assertIn("SUSPENDIDO_LISTO", datos["estados"])


class EntradasInvalidas(unittest.TestCase):
    """Todo dato inválido debe dar un ErrorEscenario con un mensaje claro, nunca otra excepción."""
    P1 = {"pid": "P1", "burst": 3}

    def rechaza(self, **cambios):
        with self.assertRaises(ErrorEscenario, msg=str(cambios)):
            desde_dict({"procesos": [self.P1], **cambios})

    def test_configuracion(self):
        for clave, valor in (("quantum", 0), ("quantum", "4"), ("quantum", 2.5), ("quantum", True), ("quantum", None),
                             ("marcos", 0), ("marcos", 10 ** 7), ("cpus", 0), ("cpus", 9), ("tlb", -1),
                             ("max_ticks", 10 ** 8), ("planificador", ["RR"]), ("planificador", None),
                             ("mediano_plazo", True), ("expropiativo", "si"), ("memoria_so", 65536),
                             ("pagina_0_residente_al_admitir", 1), ("no_existe", 1)):
            self.rechaza(config={clave: valor})

    def test_procesos(self):
        for cambio in ({"pid": ""}, {"pid": 5}, {"pid": "SO"}, {"pid": "sistema"}, {"pid": "<b>x</b>"}, {"pid": "a" * 13},
                       {"burst": 0}, {"burst": "3"}, {"burst": 10 ** 6}, {"tamano": 0}, {"tamano": -5}, {"tamano": "1"},
                       {"llegada": -1}, {"llegada": 1.5}, {"llegada": 10 ** 6}, {"prioridad": -1}, {"prioridad": "alta"},
                       {"es": [3]}, {"es": [0]}, {"es": "2"}, {"guion": "exit:0"}, {"guion": []}, {"guion": [1]},
                       {"guion": ["exit:0", "cpu:0", "exit:0"]}, {"guion": ["cpu:-1", "exit:0"]},
                       {"guion": ["cpu:@x", "exit:0"]}, {"guion": ["syscall:0", "exit:0"]}):
            self.rechaza(procesos=[{**self.P1, **cambio}])
        self.rechaza(procesos=[])
        self.rechaza(procesos={"pid": "P1"})
        self.rechaza(procesos=["P1"])
        self.rechaza(procesos=[{"pid": f"P{n}", "burst": 2} for n in range(51)])

    def test_eventos(self):
        for eventos in ([{"tick": 1, "tipo": "OTRO"}], [{"tipo": "NMI"}], [{"tick": -1, "tipo": "NMI"}],
                        [{"tick": "1", "tipo": "NMI"}], [{"tick": 1, "tipo": "KILL", "pid": "P9"}], ["NMI"], "NMI",
                        [{"tick": 1, "tipo": "MASCARA"}],
                        [{"tick": 3, "tipo": "MASCARA"}, {"tick": 2, "tipo": "DESMASCARA"}]):
            self.rechaza(eventos_externos=eventos)

    def test_formato_general(self):
        for datos in ([], "x", None, {"config": []}, {}):
            with self.assertRaises(ErrorEscenario):
                desde_dict(datos)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        total, malos = int(sys.argv[1]), 0
        for semilla in range(total):
            try:
                errores = problemas(escenario_aleatorio(semilla))
            except Exception as exc:  # en la búsqueda larga se quiere ver cualquier caída
                errores = [f"{type(exc).__name__}: {exc}"]
            if errores:
                malos += 1
                print(f"semilla {semilla}: {errores}")
        print(f"{total} escenarios aleatorios · {malos} con problemas")
        sys.exit(1 if malos else 0)
    unittest.main()
