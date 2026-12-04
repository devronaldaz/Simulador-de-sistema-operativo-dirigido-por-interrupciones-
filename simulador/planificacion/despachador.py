"""Retorno de interrupción: el planificador de corto plazo ELIGE y el despachador ENTREGA la CPU.

Son dos pasos distintos en la bitácora (Sesión 6 – Planificación, diap. 6):
  1. PLAN: el planificador muestra el momento que lo invocó, su criterio y los candidatos.
  2. TRANS (T2): el despachador guarda/carga contextos, pasa a modo usuario y salta al PC.

Con varias CPU hay una sola cola de listos global: cada CPU libre toma al mejor, y si el
algoritmo es expropiativo, el mejor de la cola reemplaza al peor de los que ejecutan.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..modelos import TipoPaso
from ..procesos import cola

if TYPE_CHECKING:
    from ..nucleo import Simulador


class Despachador:
    def __init__(self, sim: "Simulador") -> None:
        self.sim = sim
        self.cambios_contexto = 0
        self.expropiaciones_llegada = 0
        self.migraciones = 0

    def despachar(self) -> None:
        sim = self.sim
        for cpu in sim.cpus:
            if cpu.actual is None:
                sim.cpu = cpu
                self._ocupar_cpu()
        if sim.planificador.expropiativo:
            while self._expropiar_al_peor():
                self._ocupar_cpu()
        sim.cpu = sim.cpus[0]
        sim.procesos.momentos.clear()        # los momentos de este tick ya se atendieron

    def _expropiar_al_peor(self) -> bool:
        """Expropiación por llegada (SJF expropiativo, prioridades): momentos 3 y 4."""
        sim, plan = self.sim, self.sim.planificador
        listos = sim.procesos.listos
        if not listos or any(c.actual is None for c in sim.cpus):
            return False
        mejor = plan.siguiente(listos)
        cpu = max(sim.cpus, key=lambda c: plan.clave(c.actual))
        actual = cpu.actual
        if not plan.mejor_que(mejor, actual):
            return False
        sim.cpu = cpu
        self.expropiaciones_llegada += 1
        sim.procesos.expropiar(actual,
            f"{sim.procesos.momentos_texto()}. Con {plan.nombre} (expropiativo), {plan.describir(mejor)} es mejor "
            f"que {plan.describir(actual)}, así que se le quita la CPU a {actual.pid} y se guarda su contexto "
            f"(PC={actual.pc}) en su PCB.", componente=f"Planificador {plan.nombre} (expropiación)")
        return True

    def _ocupar_cpu(self) -> None:
        """Elige un proceso para la CPU en turno (`sim.cpu`), que está libre, y se la entrega."""
        sim, plan, cpu = self.sim, self.sim.planificador, self.sim.cpu
        listos = sim.procesos.listos
        if not listos:
            sim.bitacora.registrar(TipoPaso.SCHED, "Planificador", f"{cpu.nombre} libre · cola listos []",
                                   f"{cpu.nombre} ociosa (proceso inactivo)",
                                   f"No hay procesos listos: la {cpu.nombre} queda ociosa hasta la próxima interrupción.",
                                   detalle={"ociosa": {"cpu": cpu.nombre, "momentos": list(sim.procesos.momentos)}})
            return

        # 1) El planificador de corto plazo elige.
        antes = cola(listos)
        candidatos = ", ".join(plan.describir(q) for q in listos)
        datos = [plan.datos(q) for q in listos]
        p = plan.elegir(listos)
        para = "" if len(sim.cpus) == 1 else f" para la {cpu.nombre}"
        sim.bitacora.registrar(TipoPaso.PLAN, f"Planificador de corto plazo ({plan.nombre})",
            f"cola listos {antes}", f"elegido: {p.pid}",
            f"{sim.procesos.momentos_texto()}. Criterio: {plan.criterio_texto()}. "
            f"Candidatos: {candidatos} → elige a {p.pid}{para}.",
            detalle={"decision": {"cpu": cpu.nombre, "momentos": list(sim.procesos.momentos), "elegido": p.pid,
                                  "criterio": plan.criterio_texto(), "candidatos": datos}})

        # 2) El despachador hace el cambio de contexto.
        self.cambios_contexto += 1
        p.cambios_contexto += 1
        p.quantum_restante = plan.quantum
        p.ticks_seguidos = p.espera_aging = 0
        if p.primer_despacho is None:
            p.primer_despacho = sim.tick
        migra = ""
        if p.ultima_cpu not in (None, cpu.id):
            self.migraciones += 1
            migra = f" Migra de la CPU{p.ultima_cpu} a la {cpu.nombre}."
        p.ultima_cpu = cpu.id
        tlb = " La TLB se vacía (no hay ASID)." if sim.memoria.vaciar_tlb() else ""
        turno = (f" Quantum asignado: {p.quantum_restante}." if p.quantum_restante
                 else " Sin quantum: ejecuta hasta bloquearse, terminar o ser expropiado.")
        sale, cpu.salida = cpu.salida, None
        sim.procesos.poner_en_cpu(p, antes,
            f"Despacho: (1) {self._texto_saliente(sale)}; (2) carga el contexto de "
            f"{p.pid} desde su PCB (PC={p.pc}, PTBR → tabla de páginas de {p.pid}); (3) cambia el bit de modo a usuario; (4) salta a la "
            f"instrucción PC={p.pc}.{turno}{tlb}{migra}",
            detalle={"despacho": {"cpu": cpu.nombre, "sale": sale, "entra": {"pid": p.pid, "pc": p.pc},
                                  "quantum": p.quantum_restante, "tlb_vaciada": bool(tlb)}})

    @staticmethod
    def _texto_saliente(sale: dict | None) -> str:
        if sale is None:
            return "no hay proceso saliente: es el primer despacho de la CPU"
        pid = sale["pid"]
        if not sale["guarda"]:
            return f"{pid} finalizó, así que no hay un contexto que deba reanudarse"
        return f"el contexto de {pid} (PC={sale['pc']}) ya quedó guardado en su PCB"
