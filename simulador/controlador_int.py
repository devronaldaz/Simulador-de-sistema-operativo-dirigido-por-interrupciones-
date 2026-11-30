"""Controlador de interrupciones (modelo funcional de un 8259A; sección 4.2.3).

Es el único punto de entrada al SO simulado: acepta las señales en orden de
prioridad, las CUENTA y las entrega a su ISR a través de la tabla de vectores.

Orden de servicio dentro de un tick (tabla 4.3):
  1. síncronas de la instrucción (fallo, syscall, excepción)
  2. llegadas de procesos (INT 0x80 spawn emitida por init) y señales kill
  3. NMI (anidada dentro de la ISR en curso si la hay)
  4. IRQ0 (timer)
  5. IRQ14 (disco/DMA), que espera en el IRR hasta el EOI de la anterior

Con varias CPU, cada una atiende sus señales síncronas y su propio timer local;
las interrupciones externas (llegadas, kill, NMI, IRQ14) las atiende la CPU0.
Los eventos MASCARA y DESMASCARA escriben el IMR: una IRQ14 enmascarada no se
pierde, queda pendiente en el IRR hasta que se quita la máscara.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .modelos import PCB, Interrupcion, PeticionDisco, Senal, TipoInt, TipoPaso

if TYPE_CHECKING:
    from .config import EventoExterno
    from .cpu import CPU
    from .nucleo import Simulador


class ControladorInterrupciones:
    def __init__(self, sim: "Simulador") -> None:
        self.sim = sim
        self.irr: list[str] = []          # peticiones pendientes
        self.imr: set[str] = set()        # IRQ enmascaradas (vacío por defecto)
        self.IF = True                    # bandera de habilitación de interrupciones
        self.nmi_pendientes = 0

    def atender_frontera(self, sincronas: "list[tuple[CPU, Senal]]", llegadas: list[PCB], hay_timer: bool,
                         fines_disco: list[PeticionDisco], eventos: "list[EventoExterno]") -> None:
        sim = self.sim
        self.nmi_pendientes = sum(1 for e in eventos if e.tipo == "NMI")
        for e in eventos:
            if e.tipo in ("MASCARA", "DESMASCARA"):
                self._escribir_imr(e.tipo == "MASCARA")
        for cpu, senal in sincronas:
            sim.cpu = cpu
            self._aceptar(senal.tipo, senal.pid, senal.vector, senal.datos)
        sim.cpu = sim.cpus[0]
        for p in llegadas:
            self._aceptar(TipoInt.SYSCALL, p.pid, "0x80", {"servicio": "spawn"})
        for e in eventos:
            if e.tipo == "KILL":
                self._aceptar(TipoInt.SENAL, e.pid, "SIG", {})

        if "IRQ14" in self.imr:
            self._dejar_pendientes(fines_disco)
            fines_disco = []
        self.irr = (["IRQ0"] if hay_timer else []) + ["IRQ14"] * len(fines_disco)
        if hay_timer:
            irr_al_aceptar = list(self.irr)
            self.irr.remove("IRQ0")
            for cpu in sim.cpus:        # un timer local por CPU
                sim.cpu = cpu
                self.IF = False
                self._aceptar(TipoInt.TIMER, cpu.actual.pid if cpu.actual else None, "0x20", {"irr": irr_al_aceptar})
                self.eoi()
            sim.cpu = sim.cpus[0]
        self.atender_nmi()              # sin timer en este tick: la NMI se atiende sola
        for peticion in fines_disco:
            self.irr.remove("IRQ14")
            self.IF = False
            peticion.atendida = True
            self._aceptar(TipoInt.ES_DMA, peticion.pid, "0x2E", {"peticion": peticion, "tras_timer": hay_timer})
            self.eoi()

    def _dejar_pendientes(self, fines_disco: list[PeticionDisco]) -> None:
        for pet in fines_disco:
            if pet.fin == self.sim.tick:
                self.sim.bitacora.registrar(TipoPaso.SCHED, "Ctrl. de interrupciones", "IRQ14 llega · IMR={IRQ14}",
                    "IRQ14 pendiente en el IRR",
                    f"El disco terminó la operación de {pet.pid}, pero IRQ14 está enmascarada en el IMR: la petición "
                    "no se pierde, queda pendiente hasta que se quite la máscara.")

    def _escribir_imr(self, enmascarar: bool) -> None:
        antes = "IMR={" + ", ".join(sorted(self.imr)) + "}"
        if enmascarar:
            self.imr.add("IRQ14")
            causa = ("El SO enmascara IRQ14: las interrupciones del disco quedan pendientes en el IRR. El timer "
                     "(IRQ0) y la NMI no se ven afectados.")
        else:
            self.imr.discard("IRQ14")
            causa = "El SO quita la máscara de IRQ14: las peticiones pendientes en el IRR ya se pueden atender."
        self.sim.bitacora.registrar(TipoPaso.SCHED, "Ctrl. de interrupciones", antes,
                                    "IMR={" + ", ".join(sorted(self.imr)) + "}", causa)

    def atender_nmi(self) -> None:
        """La NMI no depende de IF: se atiende aunque haya una ISR en curso (anidamiento)."""
        while self.nmi_pendientes:
            self.nmi_pendientes -= 1
            actual = self.sim.cpu.actual
            self._aceptar(TipoInt.NMI, actual.pid if actual else None, "2", {"anidada": not self.IF})

    def eoi(self) -> None:
        """Fin de la ISR de una IRQ: el PIC libera la línea y se rehabilitan las interrupciones."""
        self.IF = True

    def _aceptar(self, tipo: TipoInt, pid: str | None, vector: str, datos: dict[str, Any]) -> None:
        sim = self.sim
        numero = sim.contador.contar(tipo, pid)            # único punto de conteo (R4)
        intr = Interrupcion(numero, tipo, vector, pid, sim.tick, datos)
        anterior, sim.bitacora.int_actual = sim.bitacora.int_actual, numero
        try:
            sim.ivt.rutina(vector)(sim, intr)
        finally:
            sim.bitacora.int_actual = anterior
