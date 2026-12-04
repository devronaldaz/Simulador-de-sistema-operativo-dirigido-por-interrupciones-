"""Núcleo del simulador: ciclo principal por tick (sección 4.4).

Regla de oro (sección 3.3): el bucle principal solo ejecuta una instrucción,
recoge las señales y se las entrega al controlador. Ningún gestor se invoca
directamente desde aquí, salvo el despachador en el retorno de interrupción.
"""
from __future__ import annotations

import copy

from .bitacora import Bitacora
from .config import Escenario
from .contadores import ContadorInterrupciones
from .controlador_int import ControladorInterrupciones
from .cpu import CPU
from .disco import Disco
from .eventos import Agenda
from .ivt import TablaVectores
from .memoria import GestorMemoria
from .planificacion import Planificador
from .planificacion.despachador import Despachador
from .planificacion.mediano import PlanificadorMedianoPlazo
from .procesos import GestorProcesos
from .reloj import Reloj


class Simulador:
    def __init__(self, escenario: Escenario) -> None:
        self.escenario = copy.deepcopy(escenario)   # la simulación no altera el escenario original
        self.config = self.escenario.config
        self.reloj = Reloj(self.config.periodo_timer)
        self.contador = ContadorInterrupciones([p.pid for p in self.escenario.procesos])
        self.bitacora = Bitacora(self)
        self.cpus = [CPU(self, n) for n in range(self.config.cpus)]
        self.cpu = self.cpus[0]          # CPU "en turno": la que ejecuta o atiende la ISR actual
        self.disco = Disco()
        self.planificador = Planificador(self.config)
        self.procesos = GestorProcesos(self, self.escenario.procesos)
        self.memoria = GestorMemoria(self)
        self.mediano_plazo = PlanificadorMedianoPlazo(self)
        self.despachador = Despachador(self)
        self.ivt = TablaVectores()
        self.controlador = ControladorInterrupciones(self)
        self.agenda = Agenda(self.escenario.eventos)
        self.expropiaciones = 0
        self.iniciado = False

    @property
    def tick(self) -> int:
        return self.reloj.tick

    def terminado(self) -> bool:
        return self.iniciado and self.procesos.todos_terminados()

    def iniciar(self) -> None:
        """Frontera t=0: llegadas iniciales y primer despacho."""
        self.iniciado = True
        self._frontera(0, [], False)
        self.despachador.despachar()
        self.bitacora.cerrar_tick()

    def avanzar_tick(self) -> None:
        """Un tick completo: fases F1 a F6 del informe."""
        t = self.reloj.avanzar()                                    # F1
        self.procesos.acumular_tiempos()
        senales = []
        for cpu in self.cpus:                                       # F2: cada CPU ejecuta una instrucción
            self.cpu = cpu
            senal = cpu.ejecutar()
            if senal:
                senales.append((cpu, senal))
        self.cpu = self.cpus[0]
        self._frontera(t, senales, self.reloj.hay_timer())          # F3 y F4
        self.disco.retirar()
        self.despachador.despachar()                                # F5
        self.bitacora.cerrar_tick()                                 # F6

    def _frontera(self, t: int, senales: list, hay_timer: bool) -> None:
        """F3: recoge llegadas, fines de disco y eventos externos. F4: el controlador los atiende."""
        self.controlador.atender_frontera(senales, self.procesos.llegadas(t), hay_timer,
                                          self.disco.completadas(t), self.agenda.extraer(t))

    def ejecutar(self) -> "Simulador":
        if not self.iniciado:
            self.iniciar()
        while not self.procesos.todos_terminados() and self.tick < self.config.max_ticks:
            self.avanzar_tick()
        return self
