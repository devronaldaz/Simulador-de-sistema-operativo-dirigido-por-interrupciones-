"""Bitácora transaccional, opción A (requisito R6, sección 4.7).

Cada paso guarda estado antes, estado después y causa, más una "vista" del
sistema completo (PCB, colas, memoria, MMU, contadores) para que el visor y la
consola puedan mostrar cualquier paso.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .modelos import TRANSICIONES, EntradaBitacora, Estado, TipoPaso

if TYPE_CHECKING:
    from .nucleo import Simulador


class Bitacora:
    def __init__(self, sim: "Simulador") -> None:
        self.sim = sim
        self.pasos: list[EntradaBitacora] = []
        self.instantaneas: list[dict[str, Any]] = []
        self.int_actual: int | None = None   # interrupción cuya ISR está en curso

    def registrar(self, tipo: TipoPaso, componente: str, antes: str, despues: str, causa: str,
                  transicion: dict[str, str] | None = None,
                  detalle: dict[str, Any] | None = None) -> EntradaBitacora:
        entrada = EntradaBitacora(
            paso=len(self.pasos) + 1, tick=self.sim.tick, tipo_paso=tipo, componente=componente,
            int_id=self.int_actual, antes=antes, despues=despues, causa=causa,
            contadores=self.sim.contador.instantanea(), transicion=transicion,
            int_tipo=self.sim.contador.ultimo_tipo if tipo == TipoPaso.INT else None, detalle=detalle,
            vista=self.vista())
        self.pasos.append(entrada)
        return entrada

    def _pcb(self, p) -> dict[str, Any]:
        sim = self.sim
        return {
            "pid": p.pid, "estado": p.estado.value, "pc": p.pc, "padre": p.padre, "hijos": [],
            "prioridad": p.prioridad, "burst": p.burst_total, "rafaga_restante": p.rafaga_restante()
            if p.estado not in (Estado.TERMINADO, Estado.ZOMBIE) else 0,
            "cpu_usado": p.cpu_usado, "pasos_total": len(p.guion), "fin": p.fin,
            "primer_despacho": p.primer_despacho, "quantum_restante": p.quantum_restante, "clase": p.clase,
            "espera": p.tiempo_en_estado[Estado.LISTO], "llegada": p.llegada,
            "interrupciones": sum(sim.contador.por_proceso[p.pid].values()),
            "cambios_contexto": p.cambios_contexto, "operaciones_es": p.operaciones_es,
            "senal_pendiente": p.senal_pendiente,
            "motivo": p.motivo_ultimo_cambio, "motivo_fin": p.motivo_fin,
        }

    def _quantum(self, p) -> str | None:
        q = self.sim.planificador.quantum
        return f"{q - p.quantum_restante}/{q}" if p and q and p.quantum_restante is not None else None

    def vista(self) -> dict[str, Any]:
        """Estado completo del sistema tras el paso (lo usan el visor y la consola)."""
        sim = self.sim
        actual = sim.cpus[0].actual
        mem = sim.memoria
        return {
            "tick": sim.tick,
            "cpu": actual.pid if actual else None,
            "cpus": [{"nombre": c.nombre, "pid": c.actual.pid if c.actual else None,
                      "quantum": self._quantum(c.actual)} for c in sim.cpus],
            "modo": "kernel" if self.int_actual is not None else "usuario",
            "quantum": self._quantum(actual),
            "listos": [p.pid for p in sim.procesos.listos],
            "nuevos": [p.pid for p in sim.procesos.cola_nuevos],
            "admitidos": sim.procesos.admitidos(),
            "momentos": list(sim.procesos.momentos),
            "suspendidos": [p.pid for p in sim.procesos.suspendidos],
            "imr": sorted(sim.controlador.imr) if hasattr(sim, "controlador") else [],
            "disco": [{"pid": d.pid, "tipo": d.tipo, "fin": d.fin} for d in sim.disco.peticiones],
            "marcos": [{"id": m.id, "pagina": m.etiqueta, "cargando": m.en_transito,
                        "ultimo_uso": m.ultimo_uso} for m in mem.marcos],
            "mapa": mem.filas(),
            "tablas": {p.pid: mem.tabla_paginas(p.pid) for p in sim.procesos.pcbs},
            "tlb": [(f"{c.nombre}: " if len(sim.cpus) > 1 else "") + f"{pid}.{pag}"
                    for c, tlb in zip(sim.cpus, getattr(mem, "tlbs", [])) for pid, pag in tlb],
            "mmu": mem.ultima_traduccion,
            "traduccion": mem.traduccion and dict(mem.traduccion),
            "estados": {p.pid: p.estado.value for p in sim.procesos.pcbs},
            "motivos": {p.pid: p.motivo_ultimo_cambio for p in sim.procesos.pcbs},
            "pcb": {p.pid: self._pcb(p) for p in sim.procesos.pcbs},
            "contadores": sim.contador.instantanea(),
            "por_proceso": {pid: sum(c.values()) for pid, c in sim.contador.por_proceso.items()},
            "cambios_contexto": sim.despachador.cambios_contexto,
        }

    def cerrar_tick(self) -> None:
        self.instantaneas.append(self.vista())

    def exportar(self, ruta: str | Path, resumen: dict[str, Any]) -> Path:
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(self.como_dict(resumen), ensure_ascii=False, indent=1), encoding="utf-8")
        return ruta

    def como_dict(self, resumen: dict[str, Any]) -> dict[str, Any]:
        def limpiar(valor: Any) -> Any:
            if isinstance(valor, Enum):
                return valor.value
            if isinstance(valor, dict):
                return {limpiar(k): limpiar(v) for k, v in valor.items()}
            if isinstance(valor, list):
                return [limpiar(v) for v in valor]
            return valor
        esc = self.sim.escenario
        return limpiar({
            "version": "3.0",
            "escenario": esc.nombre,
            "config": asdict(esc.config),
            "planificador": self.sim.planificador.nombre,
            "memoria": self.sim.memoria.modo,
            "procesos": [p.pid for p in self.sim.procesos.pcbs],
            "estados": [e.value for e in Estado],
            "transiciones": [{"id": i, "de": de.value, "a": a.value, "rotulo": r}
                             for (de, a), (i, r) in TRANSICIONES.items()],
            "vectores": [{"tipo": e.tipo, "vector": e.vector, "nombre": e.nombre, "rutina": e.rutina.__name__,
                          "clase": e.clase,
                          "principal": e.principal, "descripcion": e.descripcion}
                         for e in self.sim.ivt.entradas.values()],
            # Páginas que usa cada proceso: con ellas el visor también muestra las ausentes (presente = 0).
            "paginas": {p.pid: sorted({i.pagina for i in p.guion}) for p in self.sim.procesos.pcbs},
            "pasos": [asdict(p) for p in self.pasos],
            "instantaneas": self.instantaneas,
            "resumen": resumen,
        })
