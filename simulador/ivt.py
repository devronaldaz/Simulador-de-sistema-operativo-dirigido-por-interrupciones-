"""Tabla de vectores de interrupción: vector -> ISR (tabla 4.2)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from . import isr
from .modelos import TipoInt


@dataclass(frozen=True)
class EntradaIVT:
    vector: str
    nombre: str
    tipo: TipoInt
    prioridad: int | None      # None = síncrona (no compite por prioridad)
    enmascarable: bool
    rutina: Callable
    principal: bool            # False: caso de ampliación (se cuenta igual)
    clase: str
    descripcion: str


ENTRADAS = [
    EntradaIVT("2", "NMI", TipoInt.NMI, 0, False, isr.isr_nmi, False,
               "Hardware (asíncrona), no enmascarable",
               "Emergencia de hardware: no se puede enmascarar."),
    EntradaIVT("0x20", "IRQ0 timer", TipoInt.TIMER, 1, True, isr.isr_timer, True,
               "Hardware (asíncrona), enmascarable",
               "El reloj avisa que pasó el tiempo; así se controla el quantum."),
    EntradaIVT("0x2E", "IRQ14 disco/DMA", TipoInt.ES_DMA, 3, True, isr.isr_disco, True,
               "Hardware (asíncrona), enmascarable",
               "El disco avisa que terminó una lectura o la carga de una página."),
    EntradaIVT("0x80", "llamada al sistema", TipoInt.SYSCALL, None, False, isr.isr_syscall, True,
               "Software (síncrona)",
               "Se pide un servicio al SO: crear un proceso, leer del disco o terminar."),
    EntradaIVT("14", "fallo de página", TipoInt.FALLO_PAG, None, False, isr.isr_fallo_pagina, True,
               "Excepción (síncrona)",
               "La MMU avisa que la página pedida no está en memoria."),
    EntradaIVT("13", "violación de protección", TipoInt.PROTECCION, None, False, isr.isr_proteccion, False,
               "Excepción (síncrona)",
               "El proceso usó una dirección fuera de su espacio."),
    EntradaIVT("0", "error de división", TipoInt.EXCEPCION, None, False, isr.isr_excepcion, False,
               "Excepción (síncrona)",
               "La instrucción intentó dividir entre cero."),
    EntradaIVT("SIG", "señal (kill)", TipoInt.SENAL, None, False, isr.isr_senal, True,
               "Señal de software (interna del simulador)",
               "Se envía una señal a un proceso (kill) o se le entrega una pendiente."),
]


class TablaVectores:
    def __init__(self) -> None:
        self.entradas = {e.vector: e for e in ENTRADAS}

    def rutina(self, vector: str) -> Callable:
        if vector not in self.entradas:
            raise KeyError(f"vector {vector} sin ISR registrada")
        return self.entradas[vector].rutina
