"""Gestor de procesos: PCB, colas, máquina de estados y planificador de largo plazo.

Es el ÚNICO módulo que cambia `pcb.estado`, siempre a través de `_transicion()`,
que valida contra la tabla `TRANSICIONES` y deja el porqué en la bitácora.
También anota cuál de los cinco momentos de la Sesión 6 – Planificación
(diap. 9) dispara la próxima planificación.
"""
from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

from .modelos import PCB, TRANSICIONES, Estado, TipoPaso

if TYPE_CHECKING:
    from .cpu import CPU
    from .nucleo import Simulador


class TransicionInvalida(RuntimeError):
    """Se intentó un cambio de estado que no está en el mapa de estados."""


def en_ticks(n: int) -> str:
    return f"{n} tick" if n == 1 else f"{n} ticks"


def cola(procesos) -> str:
    return "[" + ", ".join(p.pid for p in procesos) + "]"


ACTIVOS = (Estado.LISTO, Estado.EJECUTANDO, Estado.BLOQUEADO, Estado.ZOMBIE)


class GestorProcesos:
    def __init__(self, sim: "Simulador", pcbs: list[PCB]) -> None:
        self.sim = sim
        self.pcbs = pcbs                    # lista de procesos (job queue)
        self.listos: deque[PCB] = deque()   # cola de listos
        self.cola_disco: list[PCB] = []     # cola de espera del disco
        self.cola_nuevos: list[PCB] = []    # esperan admisión del planificador de largo plazo
        self.suspendidos: list[PCB] = []    # fuera de memoria (planificador de mediano plazo)
        self.momentos: list[dict] = []      # momentos de planificación de este tick (diap. 9)

    # ---- consultas ----------------------------------------------------------
    pids = staticmethod(cola)

    def cpu_de(self, p: PCB) -> "CPU":
        """CPU en la que ejecuta `p`."""
        return next(c for c in self.sim.cpus if c.actual is p)

    def hay_cupo(self, liberados: int = 0) -> bool:
        """¿El grado de multiprogramación permite un proceso más en memoria?"""
        grado = self.sim.config.grado_multiprogramacion
        return not grado or self.admitidos() - liberados < grado

    def pcb(self, pid: str) -> PCB:
        return next(p for p in self.pcbs if p.pid == pid)

    def llegadas(self, tick: int) -> list[PCB]:
        return [p for p in self.pcbs if p.estado == Estado.NUEVO and p.llegada == tick and p not in self.cola_nuevos]

    def todos_terminados(self) -> bool:
        return all(p.estado == Estado.TERMINADO for p in self.pcbs)

    def admitidos(self) -> int:
        return sum(1 for p in self.pcbs if p.estado in ACTIVOS)

    def acumular_tiempos(self) -> None:
        for p in self.pcbs:
            if p.estado in p.tiempo_en_estado:
                p.tiempo_en_estado[p.estado] += 1

    # ---- momentos de planificación (Sesión 6 – Planificación, diap. 9) ----------
    def anotar_momento(self, numero: int, texto: str) -> None:
        """`numero` va de 1 a 5, como en la diapositiva; 0 si lo causa el mediano plazo."""
        self.momentos.append({"n": numero, "texto": texto})

    def momentos_texto(self) -> str:
        lista = "; ".join((f"{m['n']} · " if m["n"] else "(mediano plazo) ") + m["texto"] for m in self.momentos)
        return f"Momento{'s' if len(self.momentos) > 1 else ''} de planificación {lista}"

    @staticmethod
    def _anotar_salida(cpu: "CPU", p: PCB, destino: Estado) -> None:
        """Guarda quién dejó la CPU. Si finalizó, no tiene un contexto que deba reanudarse."""
        cpu.salida = {"pid": p.pid, "pc": p.pc, "estado": destino.value,
                      "guarda": destino in (Estado.LISTO, Estado.BLOQUEADO)}

    # ---- transiciones ----------------------------------------------------------
    def _transicion(self, p: PCB, destino: Estado, componente: str, causa: str, antes: str, despues: str,
                    detalle: dict | None = None) -> None:
        clave = (p.estado, destino)
        if clave not in TRANSICIONES:
            raise TransicionInvalida(f"{p.pid}: {p.estado.value} → {destino.value} no existe en el mapa de estados")
        origen = p.estado
        p.estado, p.motivo_ultimo_cambio, p.tick_ultimo_cambio = destino, causa, self.sim.tick
        ident, rotulo = TRANSICIONES[clave]
        self.sim.bitacora.registrar(
            TipoPaso.TRANS, componente, f"{p.pid}: {origen.value} · {antes}", f"{p.pid}: {destino.value} · {despues}",
            causa, transicion={"pid": p.pid, "de": origen.value, "a": destino.value, "id": ident, "rotulo": rotulo},
            detalle=detalle)
        self.verificar_invariantes()

    # ---- planificador de largo plazo (admisión) -------------------------------
    def solicitar_admision(self, p: PCB) -> None:
        """Lo llama la ISR de spawn: decide si el proceso entra o espera."""
        cfg = self.sim.config
        if not self.hay_cupo():
            self.cola_nuevos.append(p)
            self.sim.bitacora.registrar(TipoPaso.PLAN, "Planificador de largo plazo",
                f"admitidos: {self.admitidos()}", f"{p.pid} espera en NUEVO · cola de nuevos {cola(self.cola_nuevos)}",
                f"Grado de multiprogramación {cfg.grado_multiprogramacion} alcanzado: {p.pid} no se admite todavía; "
                "entrará cuando termine otro proceso.")
            return
        self.sim.memoria.admitir(p)
        self.admitir(p)

    def admitir_pendientes(self) -> None:
        """Al terminar un proceso, el planificador de largo plazo revisa la cola de nuevos."""
        self.sim.mediano_plazo.reanudar_pendientes()      # primero, los que ya estaban en el sistema
        while self.cola_nuevos:
            if not self.hay_cupo():
                return
            p = self.cola_nuevos[0]
            self.sim.memoria.admitir(p)
            self.cola_nuevos.pop(0)
            self.sim.bitacora.registrar(TipoPaso.PLAN, "Planificador de largo plazo",
                f"cola de nuevos {cola([p] + self.cola_nuevos)}", f"admite a {p.pid}",
                f"Se liberó un lugar (grado de multiprogramación): el planificador de largo plazo admite a {p.pid}.")
            self.admitir(p)

    def admitir(self, p: PCB) -> None:                                   # T1
        antes = cola(self.listos)
        self.listos.append(p)
        self.anotar_momento(4, f"se creó {p.pid}")
        self._transicion(p, Estado.LISTO, "Gestor de procesos",
                         f"Admisión: el SO creó el PCB de {p.pid} y completó su preparación; "
                         "entra al final de la cola de listos.",
                         f"en creación · cola listos {antes}", f"cola listos {cola(self.listos)}")

    # ---- corto plazo -----------------------------------------------------------
    def poner_en_cpu(self, p: PCB, cola_antes: str, causa: str, detalle: dict | None = None) -> None:  # T2
        cpu = self.sim.cpu
        cpu.actual = p
        self._transicion(p, Estado.EJECUTANDO, "Despachador (cambio de contexto)", causa,
                         f"cola listos {cola_antes}", f"{cpu.nombre}={p.pid} · cola listos {cola(self.listos)}", detalle)

    def expropiar(self, p: PCB, causa: str, componente: str | None = None) -> None:   # T3
        antes = cola(self.listos)
        cpu = self.cpu_de(p)
        self.listos.append(p)
        cpu.actual = None
        self._anotar_salida(cpu, p, Estado.LISTO)
        self.anotar_momento(2, f"{p.pid} pasó de ejecutando a listo")
        self._transicion(p, Estado.LISTO, componente or f"Planificador {self.sim.planificador.nombre} (cambio de contexto)",
                         causa, f"{cpu.nombre}={p.pid} · cola listos {antes}",
                         f"{cpu.nombre} libre · cola listos {cola(self.listos)}")

    def bloquear(self, p: PCB, causa: str, espera: str = "disco") -> None:   # T4
        """`espera`: "disco" (read), "página" (DMA de un fallo) o "marco" (ninguno disponible)."""
        antes = cola(self.cola_disco)
        self.cola_disco.append(p)
        p.espera_en = espera
        cpu = self.cpu_de(p)
        cpu.actual = None
        self._anotar_salida(cpu, p, Estado.BLOQUEADO)
        self.anotar_momento(1, f"{p.pid} se bloqueó")
        self._transicion(p, Estado.BLOQUEADO, "Gestor de procesos", causa,
                         f"{cpu.nombre}={p.pid} · cola disco {antes}", f"{cpu.nombre} libre · cola disco {cola(self.cola_disco)}")

    def desbloquear(self, p: PCB, causa: str) -> None:                   # T5 (o T11 si está suspendido)
        if p.estado == Estado.SUSPENDIDO_BLOQUEADO:
            p.espera_en = None
            self._transicion(p, Estado.SUSPENDIDO_LISTO, "Gestor de procesos", causa,
                             "en swap · espera E/S", "en swap · listo para volver")
            return
        antes_d, antes_l = cola(self.cola_disco), cola(self.listos)
        self.cola_disco.remove(p)
        p.espera_en = None
        self.listos.append(p)
        self.anotar_momento(3, f"{p.pid} pasó de bloqueado a listo por fin de E/S")
        self._transicion(p, Estado.LISTO, "Gestor de procesos", causa,
                         f"cola disco {antes_d} · cola listos {antes_l}",
                         f"cola disco {cola(self.cola_disco)} · cola listos {cola(self.listos)}")

    # ---- mediano plazo: suspender y reanudar ------------------------------------
    def suspender(self, p: PCB, causa: str) -> None:                     # T9 y T10
        self.suspendidos.append(p)
        if p.estado == Estado.LISTO:
            antes = cola(self.listos)
            self.listos.remove(p)
            self._transicion(p, Estado.SUSPENDIDO_LISTO, "Gestor de procesos", causa,
                             f"cola listos {antes}", f"cola listos {cola(self.listos)} · suspendidos {cola(self.suspendidos)}")
        else:
            antes = cola(self.cola_disco)
            self.cola_disco.remove(p)
            self._transicion(p, Estado.SUSPENDIDO_BLOQUEADO, "Gestor de procesos", causa,
                             f"cola disco {antes}", f"cola disco {cola(self.cola_disco)} · suspendidos {cola(self.suspendidos)}")

    def reanudar(self, p: PCB) -> None:                                  # T12
        antes = cola(self.suspendidos)
        self.suspendidos.remove(p)
        self.listos.append(p)
        self.anotar_momento(0, f"{p.pid} volvió de swap a listo")
        self._transicion(p, Estado.LISTO, "Gestor de procesos",
                         f"Mediano plazo: {p.pid} ya está otra vez en memoria; entra al final de la cola de listos "
                         f"y seguirá desde PC={p.pc}.",
                         f"suspendidos {antes}", f"cola listos {cola(self.listos)}")

    # ---- finalización: inmediata (T6) o pasando por zombie (T7 + T8) -----------
    def terminar(self, p: PCB, causa: str) -> None:
        p.fin, p.motivo_fin = self.sim.tick, causa
        cpu = self.cpu_de(p)
        cpu.actual = None
        inmediata = self.sim.config.politica_zombie == "inmediata"
        self._anotar_salida(cpu, p, Estado.TERMINADO if inmediata else Estado.ZOMBIE)
        self.anotar_momento(5, f"{p.pid} finalizó")
        if inmediata:
            self._transicion(p, Estado.TERMINADO, "Gestor de procesos", causa, f"{cpu.nombre}={p.pid}", f"{cpu.nombre} libre")
            self.sim.memoria.liberar(p)
            self.admitir_pendientes()
        else:
            p.zombie_desde = self.sim.tick
            self._transicion(p, Estado.ZOMBIE, "Gestor de procesos",
                             f"{causa} Pasa a ZOMBIE: deja de competir por la CPU pero conserva su PCB y su memoria "
                             f"hasta que init recoja su estado de salida (en {en_ticks(self.sim.config.recolector_ticks)}).",
                             f"{cpu.nombre}={p.pid}", f"{cpu.nombre} libre · recursos retenidos")

    def recolectar(self, p: PCB) -> None:                                # T8
        self._transicion(p, Estado.TERMINADO, "Recolector (init)",
                         f"init recoge el estado de salida de {p.pid} (equivale a wait) tras "
                         f"{en_ticks(self.sim.tick - p.zombie_desde)} como zombie: ahora sí se liberan su PCB y su memoria.",
                         "recursos retenidos", "recursos liberados")
        self.sim.memoria.liberar(p)
        self.admitir_pendientes()

    # ---- invariantes E1–E5 -------------------------------------------------------
    def verificar_invariantes(self) -> None:
        ejecutando = [p for p in self.pcbs if p.estado == Estado.EJECUTANDO]
        en_cpu = [c.actual for c in self.sim.cpus if c.actual is not None]
        assert len(ejecutando) <= len(self.sim.cpus), "E1: más procesos en EJECUTANDO que CPU"
        assert sorted(map(id, ejecutando)) == sorted(map(id, en_cpu)), "E1: las CPU no coinciden con los EJECUTANDO"
        for p in self.pcbs:
            en_listos = sum(1 for q in self.listos if q is p)
            en_disco = sum(1 for q in self.cola_disco if q is p)
            if p.estado == Estado.LISTO:
                assert en_listos == 1 and en_disco == 0, f"E2: {p.pid} LISTO no está una vez en la cola de listos"
            elif p.estado == Estado.BLOQUEADO:
                assert en_disco == 1 and en_listos == 0, f"E3: {p.pid} BLOQUEADO no está en una cola de espera"
            else:
                assert en_listos == 0 and en_disco == 0, f"E4: {p.pid} {p.estado.value} no debe estar en colas"
            suspendido = p.estado in (Estado.SUSPENDIDO_LISTO, Estado.SUSPENDIDO_BLOQUEADO)
            assert (p in self.suspendidos) == suspendido, f"E5: {p.pid} y la lista de suspendidos no coinciden"
