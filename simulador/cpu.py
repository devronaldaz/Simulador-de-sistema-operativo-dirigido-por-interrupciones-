"""CPU simulada: ejecuta UNA instrucción por tick a través de la MMU y solo señala (no decide política)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .modelos import PCB, Senal, TipoInt, TipoPaso

if TYPE_CHECKING:
    from .nucleo import Simulador


class CPU:
    def __init__(self, sim: "Simulador", numero: int = 0) -> None:
        self.sim = sim
        self.id = numero
        self.actual: PCB | None = None
        self.salida: dict | None = None      # el último proceso que dejó esta CPU (cambio de contexto)

    @property
    def nombre(self) -> str:
        """CPU si hay una sola; CPU0, CPU1... si hay varias."""
        return "CPU" if self.sim.config.cpus == 1 else f"CPU{self.id}"

    def ejecutar(self) -> Senal | None:
        """Fase F2 del tick. Devuelve la señal síncrona que produjo la instrucción, si hubo."""
        p = self.actual
        if p is None:
            return None
        if p.senal_pendiente:                 # la señal se entrega al volver a modo usuario
            return Senal(TipoInt.SENAL, p.pid, "SIG", {"entrega": True, "senal": p.senal_pendiente})
        ins = p.instruccion_actual
        acceso = self.sim.memoria.acceder(p, ins, escritura=ins.op == "write")
        if not acceso.ok:
            if acceso.falla == TipoInt.FALLO_PAG:
                # Fault: la instrucción no se completa y el PC NO avanza (se reintentará).
                return Senal(TipoInt.FALLO_PAG, p.pid, "14",
                             {"pagina": ins.pagina, "instruccion": str(ins), "mmu": acceso.texto})
            return Senal(TipoInt.PROTECCION, p.pid, "13", {"instruccion": str(ins), "mmu": acceso.texto})

        reintento = (f" REINTENTO de la instrucción que falló en t={p.reintento_desde}."
                     if p.reintento_desde is not None else "")
        p.reintento_desde = None
        p.fallos_seguidos = 0
        p.instrucciones_completadas += 1
        p.cpu_usado += 1

        if ins.op in ("cpu", "write"):
            self.sim.bitacora.registrar(TipoPaso.EXEC, self.nombre, f"{p.pid}: PC={p.pc}", f"{p.pid}: PC={p.pc + 1}",
                f"Ejecuta {ins}. {acceso.texto}; uso del marco = t{self.sim.tick}.{reintento}")
            p.pc += 1
            return None
        if ins.op in ("syscall", "read"):
            p.pc += 1
            servicio = ins.nombre if ins.op == "syscall" else "read"
            return Senal(TipoInt.SYSCALL, p.pid, "0x80", {"servicio": servicio, "reintento": reintento})
        if ins.op == "exit":
            return Senal(TipoInt.SYSCALL, p.pid, "0x80", {"servicio": "exit", "reintento": reintento})
        return Senal(TipoInt.EXCEPCION, p.pid, "0", {"reintento": reintento})   # div0
