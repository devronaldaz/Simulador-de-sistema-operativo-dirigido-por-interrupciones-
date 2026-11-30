"""Planificador de mediano plazo: decide qué procesos siguen en memoria (swapping).

"Determina si agrega más programas a los que ya están parcialmente o totalmente
en memoria principal" (Sesión 6 – Planificación, diap. 4). No corre por
iniciativa propia: lo invocan la ISR del timer y el fin de un proceso.

Suspende (saca a swap) en dos casos:
  1. Admisión: hay procesos en NUEVO que no entran (memoria o grado de
     multiprogramación) y un proceso bloqueado en un read ocupa el lugar.
  2. Hiperpaginación: la demanda D = Σ|W(t, Δ)| supera los marcos. La solución
     es reducir la multiprogramación (Semana 14, diap. 43).

Reanuda al suspendido más antiguo cuando vuelve a caber, o cuando no queda
ningún proceso activo en memoria (así el sistema siempre avanza).

Simplificación: la copia a swap y desde swap no consume ticks. En memoria
paginada el costo aparece después, como fallos de página del proceso reanudado.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..modelos import PCB, Estado, TipoPaso

if TYPE_CHECKING:
    from ..nucleo import Simulador

EN_MEMORIA = (Estado.LISTO, Estado.EJECUTANDO, Estado.BLOQUEADO)
COMPONENTE = "Planificador de mediano plazo"


class PlanificadorMedianoPlazo:
    def __init__(self, sim: "Simulador") -> None:
        self.sim = sim
        self.activo = sim.config.mediano_plazo == "on"
        self.suspensiones = self.reanudaciones = 0

    # ---- entrada: la llama la ISR del timer ---------------------------------
    def revisar(self) -> None:
        if not self.activo:
            return
        self.reanudar_pendientes()
        if self.sim.procesos.cola_nuevos:
            self._suspender_por_admision()
        self._suspender_por_hiperpaginacion()

    # ---- consultas -----------------------------------------------------------
    def _en_memoria(self) -> list[PCB]:
        return [p for p in self.sim.procesos.pcbs if p.estado in EN_MEMORIA]

    def _demanda(self, procesos: list[PCB]) -> int:
        """D = Σ|W|: cada proceso necesita al menos un marco."""
        return sum(max(1, len(self.sim.memoria.conjunto_trabajo(p.pid))) for p in procesos)

    def _suspendibles(self) -> list[PCB]:
        """Se puede sacar a quien no ejecuta ni tiene una transferencia o una espera de marco pendiente."""
        return [p for p in self._en_memoria()
                if p.estado == Estado.LISTO or (p.estado == Estado.BLOQUEADO and p.espera_en == "disco")]

    # ---- reanudar (T13) --------------------------------------------------------
    def reanudar_pendientes(self) -> None:
        if not self.activo:
            return
        sim = self.sim
        for p in [q for q in sim.procesos.suspendidos if q.estado == Estado.SUSPENDIDO_LISTO]:
            en_memoria = self._en_memoria()
            if not sim.procesos.hay_cupo() or not sim.memoria.cabe(p):
                return
            if sim.memoria.modo == "paginada":
                demanda, marcos = self._demanda([*en_memoria, p]), sim.config.marcos
                if en_memoria and demanda > marcos:
                    return
                razon = (f"con él la demanda es D={demanda} ≤ {marcos} marcos" if demanda <= marcos
                         else "no queda ningún otro proceso activo en memoria")
            else:
                razon = "hay un hueco donde cabe"
            sim.bitacora.registrar(TipoPaso.PLAN, COMPONENTE, f"suspendidos {sim.procesos.pids(sim.procesos.suspendidos)}",
                                   f"elegido para reanudar: {p.pid}",
                                   f"{p.pid} es el suspendido listo más antiguo y {razon}: se trae de swap a memoria.")
            self.reanudaciones += 1
            sim.memoria.recargar(p)
            sim.procesos.reanudar(p)

    # ---- suspender (T10 y T11) -------------------------------------------------
    def _suspender_por_admision(self) -> None:
        sim = self.sim
        if any(p.estado == Estado.SUSPENDIDO_LISTO for p in sim.procesos.suspendidos):
            return                                       # primero vuelven los que ya estaban en el sistema
        nuevo = sim.procesos.cola_nuevos[0]
        fin_es = {d.pid: d.fin for d in sim.disco.peticiones}
        victimas = [p for p in self._suspendibles() if p.estado == Estado.BLOQUEADO
                    and sim.procesos.hay_cupo(liberados=1) and sim.memoria.cabe(nuevo, sin=p)]
        if not victimas:
            return
        victima = max(victimas, key=lambda p: (fin_es.get(p.pid, 0), p.pid))
        self._suspender(victima,
            f"{nuevo.pid} espera en NUEVO y no entra. {victima.pid} está bloqueado en E/S hasta "
            f"t={fin_es.get(victima.pid)}: ocupa memoria sin poder usar la CPU, así que se saca a swap "
            f"para admitir a {nuevo.pid}.")
        sim.procesos.admitir_pendientes()

    def _suspender_por_hiperpaginacion(self) -> None:
        sim = self.sim
        if sim.memoria.modo != "paginada":
            return
        en_memoria = self._en_memoria()
        demanda, marcos = self._demanda(en_memoria), sim.config.marcos
        victimas = self._suspendibles()
        if len(en_memoria) < 2 or demanda <= marcos or not victimas:
            return
        victima = max(victimas, key=lambda p: (p.prioridad, p.llegada, sim.procesos.pcbs.index(p)))
        detalle = " + ".join(f"{p.pid}:{max(1, len(sim.memoria.conjunto_trabajo(p.pid)))}" for p in en_memoria)
        self._suspender(victima,
            f"Riesgo de hiperpaginación: la demanda D = Σ|W(t, Δ={sim.config.ws_delta})| = {detalle} = {demanda} "
            f"supera los {marcos} marcos. Se reduce la multiprogramación suspendiendo a {victima.pid} (el de menor "
            "prioridad y, a igualdad, el más reciente).")

    def _suspender(self, p: PCB, causa: str) -> None:
        sim = self.sim
        sim.bitacora.registrar(TipoPaso.PLAN, COMPONENTE, f"en memoria {sim.procesos.pids(self._en_memoria())}",
                               f"elegido para suspender: {p.pid}", causa)
        self.suspensiones += 1
        sim.procesos.suspender(p, f"Mediano plazo: {p.pid} se saca de memoria a swap; conserva su PCB "
                                  f"(PC={p.pc}) y no compite por la CPU.")
        sim.memoria.descargar(p)
