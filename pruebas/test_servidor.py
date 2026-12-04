"""API del servidor local del visor: opciones, escenarios y simulación."""
import json
import threading
import unittest
import urllib.error
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer

from simulador import servidor


class TestServidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(servidor.Manejador, directory=str(servidor.VISOR)))
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def _post(self, cuerpo):
        req = urllib.request.Request(f"{self.url}/api/simular", data=json.dumps(cuerpo).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_opciones_listan_los_algoritmos(self):
        with urllib.request.urlopen(f"{self.url}/api/opciones") as r:
            datos = json.load(r)
        self.assertEqual(set(datos["planificadores"]), {"FCFS", "LIFO", "SJF", "RR", "PRIORIDAD"})
        self.assertEqual(set(datos["reemplazo"]), {"FIFO", "LRU", "OPTIMO", "CLOCK"})
        self.assertNotIn("cpus", datos["por_defecto"])      # una sola CPU: no es una opción

    def test_opciones_describen_cada_algoritmo(self):
        """El visor usa estos datos para mostrar solo las casillas que influyen."""
        with urllib.request.urlopen(f"{self.url}/api/opciones") as r:
            datos = json.load(r)
        self.assertEqual(set(datos["algoritmos"]), set(datos["planificadores"]))
        self.assertEqual([k for k, v in datos["algoritmos"].items() if v["quantum"]], ["RR"])
        self.assertEqual([k for k, v in datos["algoritmos"].items() if v["expropiativo"]], ["PRIORIDAD"])
        self.assertEqual(datos["algoritmos"]["SJF"]["criterio"], "rafaga")

    def test_escenarios_de_ejemplo(self):
        with urllib.request.urlopen(f"{self.url}/api/escenarios") as r:
            lista = json.load(r)
        self.assertEqual([e["archivo"].removesuffix(".json") for e in lista], servidor.ORDEN)

    def test_los_escenarios_visibles_cubren_lo_pedido(self):
        tipos, transiciones = set(), set()
        for e in servidor.escenarios():
            traza = servidor.simular(e["datos"])
            tipos |= {t for t, n in traza["resumen"]["por_tipo"].items() if n}
            transiciones |= {p["transicion"]["id"] for p in traza["pasos"] if p["transicion"]}
        # Las acotaciones nombran la división entre cero y la E/S; el informe, además, la NMI.
        self.assertLessEqual({"TIMER", "ES_DMA", "SYSCALL", "FALLO_PAG", "SENAL", "EXCEPCION", "NMI"}, tipos)
        self.assertLessEqual({f"T{n}" for n in range(1, 9)}, transiciones)

    def test_hay_un_escenario_para_cada_algoritmo(self):
        usados = {e["datos"]["config"]["planificador"] for e in servidor.escenarios()}
        self.assertEqual(usados, set(servidor.ALGORITMOS))

    def test_simular_devuelve_la_traza_con_el_algoritmo_elegido(self):
        demo = servidor.escenarios()[0]["datos"]
        demo["config"].update(planificador="FCFS", reemplazo="FIFO")
        codigo, traza = self._post(demo)
        self.assertEqual(codigo, 200)
        self.assertEqual(traza["planificador"], "FCFS")
        self.assertEqual(traza["config"]["reemplazo"], "FIFO")
        self.assertGreater(len(traza["pasos"]), 0)

    def test_escenario_invalido_responde_400(self):
        codigo, cuerpo = self._post({"config": {}, "procesos": [{"pid": "P1", "guion": ["cpu:0"]}]})
        self.assertEqual(codigo, 400)
        self.assertIn("exit", cuerpo["error"])

    def test_detecta_el_puerto_ocupado(self):
        puerto = self.srv.server_address[1]
        self.assertTrue(servidor.puerto_ocupado(puerto))
        self.assertEqual(servidor.main(["--puerto", str(puerto)]), 1)

    def test_sirve_el_visor(self):
        with urllib.request.urlopen(f"{self.url}/") as r:
            self.assertIn("pantalla-inicio", r.read().decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
