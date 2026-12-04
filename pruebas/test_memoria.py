"""Gestión de memoria: MMU, reemplazo y TLB."""
import unittest

from simulador.memoria.gestor import conjunto_de_trabajo, eat_fallos, eat_tlb, traducir_paginada
from utilidades import correr


class FormulasDeLaSemana14(unittest.TestCase):
    def test_traduccion_paginada(self):
        self.assertEqual(traducir_paginada(13322, 4096, 9), (3, 1034, 37898))
        self.assertEqual(traducir_paginada(21005, 4096, 12), (5, 525, 49677))
        self.assertEqual(divmod(9000, 4096), (2, 808))

    def test_eat_y_conjunto_de_trabajo(self):
        self.assertAlmostEqual(eat_fallos(0.00001, 100, 10_000_000), 200, delta=0.01)
        self.assertEqual(eat_tlb(20, 1.0, 100), 120)
        self.assertEqual(conjunto_de_trabajo([7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2], 13, 6), {0, 2, 3, 4})


class AlgoritmosDeReemplazo(unittest.TestCase):
    def test_cadena_de_la_semana_14(self):
        fallos = {r: correr("m1_reemplazo_semana14.json", reemplazo=r)[1]["fallos_pagina"]
                  for r in ("FIFO", "LRU", "OPTIMO", "CLOCK")}
        self.assertEqual(fallos, {"FIFO": 10, "LRU": 9, "OPTIMO": 7, "CLOCK": 9})

    def test_belady_con_optimo(self):
        self.assertEqual(correr("s3b_cadena_clasica.json", reemplazo="OPTIMO", marcos=3)[1]["fallos_pagina"], 7)
        self.assertEqual(correr("s3b_cadena_clasica.json", reemplazo="OPTIMO", marcos=4)[1]["fallos_pagina"], 6)


class MMUPaginada(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sim, cls.res = correr("m3_tlb_bits_local.json")

    def test_mapa_por_frames_en_hexadecimal(self):
        mapa = self.sim.bitacora.pasos[0].vista["mapa"]
        self.assertEqual([f["proceso"] for f in mapa[:2]], ["SO", "SO"])          # marcos del SO
        self.assertEqual((mapa[3]["inicio"], mapa[3]["fin"]), ("0x3000", "0x3FFF"))  # 12 288 a 16 383

    def test_si_no_hay_proceso_dice_so(self):
        """Los frames vacíos dicen SO y Libre; los reservados, SO y Ocupado."""
        for nombre in ("d1_demo_central.json", "m3_tlb_bits_local.json"):
            sim, _ = correr(nombre)
            reservados = sim.config.marcos_so
            for paso in sim.bitacora.pasos:
                for f in paso.vista["mapa"]:
                    if f["n"] < reservados:
                        self.assertEqual((f["proceso"], f["estado"]), ("SO", "Ocupado"))
                    else:
                        self.assertEqual(f["proceso"] == "SO", f["estado"] == "Libre", f"{nombre}, paso {paso.paso}, frame {f['n']}")
            self.assertEqual({(f["proceso"], f["estado"]) for f in sim.bitacora.pasos[-1].vista["mapa"][reservados:]}, {("SO", "Libre")})

    def test_fallo_de_tlb_no_es_fallo_de_pagina(self):
        m = self.res["memoria"]
        self.assertGreater(m["tlb_fallos"], m["fallos"])
        self.assertEqual(self.res["fallos_pagina"], m["fallos"])

    def test_bit_m_y_swap(self):
        self.assertEqual(self.res["memoria"]["escrituras_swap"], 1)

    def test_reemplazo_local(self):
        for paso in self.sim.bitacora.pasos:
            if paso.componente.startswith("Gestor de memoria (CLOCK)"):
                pid_victima = paso.despues.split(":")[1].split(".")[0]
                self.assertIn(f"{pid_victima}.", paso.causa)
                self.assertIn("alcance local", paso.causa)

    def test_traduccion_visible_en_cada_acceso(self):
        ejecuciones = [p for p in self.sim.bitacora.pasos if p.tipo_paso.value == "EXEC"]
        self.assertTrue(all("MMU: VA=" in p.causa and "PA=" in p.causa for p in ejecuciones))


if __name__ == "__main__":
    unittest.main()
