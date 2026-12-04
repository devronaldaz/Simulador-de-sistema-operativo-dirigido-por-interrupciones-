"""Exporta la traza de un escenario como tablas Markdown para el informe (tarea A07).

Uso (desde la raíz del repositorio):
    python docs/herramientas/exportar_traza.py                      # E1 → docs/TRAZA_E1.md
    python docs/herramientas/exportar_traza.py ESCENARIO SALIDA.md [--opcion valor ...]

Las cifras salen del programa, nunca a mano: si el motor cambia, se vuelve a correr.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from simulador import Simulador, cargar_escenario, resumen  # noqa: E402
from simulador.modelos import TipoInt  # noqa: E402


def celda(texto) -> str:
    return str(texto).replace("|", "\\|").replace("\n", " ")


def exportar(escenario: Path, destino: Path, **opciones) -> None:
    sim = Simulador(cargar_escenario(escenario, **opciones)).ejecutar()
    r = resumen(sim)
    absoluta = escenario.resolve()
    ruta = absoluta.relative_to(RAIZ).as_posix() if absoluta.is_relative_to(RAIZ) else escenario.name
    tipos = [t.value for t in TipoInt]
    L = [f"# Traza del escenario: {sim.escenario.nombre}", "",
         f"Generada con `python docs/herramientas/exportar_traza.py` a partir de `{ruta}`. "
         "Cada fila es un paso atómico de la bitácora (opción A): estado antes, estado después y causa.", "",
         "## Resumen", "",
         f"- Planificador: **{r['planificador']}** · ticks: **{r['ticks']}** · pasos: **{r['pasos']}** "
         f"· interrupciones: **{r['interrupciones']}** · cambios de contexto: **{r['cambios_contexto']}**",
         f"- Fallos de página: {r['fallos_pagina']} · reemplazos: {r['reemplazos']} · expropiaciones por quantum: "
         f"{r['expropiaciones']}",
         f"- Promedios: espera {r['promedios']['espera']} · retorno {r['promedios']['retorno']} · respuesta "
         f"{r['promedios']['respuesta']} · uso de CPU {r['uso_cpu']} % · throughput {r['throughput']} procesos/tick",
         f"- Invariantes del contador: {', '.join(r['invariantes'])}", "",
         "## Interrupciones por proceso y tipo (R4)", "",
         "| Proceso | " + " | ".join(tipos) + " | Total |", "|---|" + "--:|" * (len(tipos) + 1)]
    for pid, c in r["por_proceso"].items():
        L.append(f"| {pid} | " + " | ".join(str(c[t]) for t in tipos) + f" | {sum(c.values())} |")
    L.append("| **Total** | " + " | ".join(f"**{r['por_tipo'][t]}**" for t in tipos) + f" | **{r['interrupciones']}** |")
    L += ["", "## Métricas por proceso", "", "| Proceso | Llegada | Fin | Retorno | Espera | Respuesta | Clase |",
          "|---|--:|--:|--:|--:|--:|---|"]
    for m in r["metricas"]:
        L.append(f"| {m['pid']} | {m['llegada']} | {m['fin']} | {m['retorno']} | {m['espera']} | {m['respuesta']} "
                 f"| {m['clase']} |")
    L += ["", "## Traza paso a paso", "",
          "| Paso | t | Tipo | INT | Componente | Antes | Después | Transición | Causa |",
          "|--:|--:|---|--:|---|---|---|---|---|"]
    for p in sim.bitacora.pasos:
        tr = p.transicion
        trans = f"{tr['id']}: {tr['pid']} {tr['de']} → {tr['a']}" if tr else ""
        L.append(f"| {p.paso} | {p.tick} | {p.tipo_paso.value} | {p.int_id or ''} | {celda(p.componente)} "
                 f"| {celda(p.antes)} | {celda(p.despues)} | {trans} | {celda(p.causa)} |")
    L += ["", "## Colas al final de cada tick", "", "| t | CPU | Listos | Disco | Estados |", "|--:|---|---|---|---|"]
    for foto in sim.bitacora.instantaneas:
        cpus = ", ".join(f"{c['nombre']}={c['pid'] or 'libre'}" for c in foto["cpus"])
        disco = ", ".join(f"{d['pid']} hasta t={d['fin']}" for d in foto["disco"]) or "—"
        estados = ", ".join(f"{pid} {e}" for pid, e in foto["estados"].items())
        L.append(f"| {foto['tick']} | {cpus} | [{', '.join(foto['listos'])}] | {disco} | {estados} |")
    destino.write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print(f"Escrito {destino} ({r['pasos']} pasos)")


def main(argv: list[str]) -> None:
    if not argv:
        exportar(RAIZ / "escenarios" / "e1_tres_procesos_rr4.json", RAIZ / "docs" / "TRAZA_E1.md")
        return
    opciones = {}
    resto = argv[2:]
    for clave, valor in zip(resto[::2], resto[1::2]):
        opciones[clave.lstrip("-").replace("-", "_")] = int(valor) if valor.isdigit() else valor
    exportar(Path(argv[0]), Path(argv[1]), **opciones)


if __name__ == "__main__":
    main(sys.argv[1:])
