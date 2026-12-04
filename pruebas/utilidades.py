"""Utilidades comunes de las pruebas."""
from __future__ import annotations

from pathlib import Path

from simulador import Simulador, cargar_escenario, resumen

RAIZ = Path(__file__).resolve().parent.parent
DATOS = Path(__file__).resolve().parent / "datos"
# Los escenarios que muestra el visor y los que solo sirven para probar el motor.
CARPETAS = (RAIZ / "escenarios", Path(__file__).resolve().parent / "escenarios")


def todos_los_escenarios() -> list[Path]:
    return sorted((f for carpeta in CARPETAS for f in carpeta.glob("*.json")), key=lambda f: f.name)


def correr(nombre: str, **config):
    """Ejecuta un escenario de cualquiera de las dos carpetas y devuelve (simulador, resumen)."""
    ruta = next(carpeta / nombre for carpeta in CARPETAS if (carpeta / nombre).exists())
    sim = Simulador(cargar_escenario(ruta, **config)).ejecutar()
    return sim, resumen(sim)
