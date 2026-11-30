"""Disco con DMA: cada petición termina tras una latencia fija y avisa con IRQ14."""
from __future__ import annotations

from .modelos import PeticionDisco


class Disco:
    def __init__(self) -> None:
        self.peticiones: list[PeticionDisco] = []

    def programar(self, peticion: PeticionDisco) -> None:
        self.peticiones.append(peticion)

    def completadas(self, tick: int) -> list[PeticionDisco]:
        """Peticiones terminadas cuya IRQ14 sigue pendiente (incluye las que esperan por la máscara)."""
        return [p for p in self.peticiones if p.fin <= tick]

    def retirar(self) -> None:
        """Quita las peticiones cuya IRQ14 ya se atendió; una enmascarada sigue pendiente."""
        self.peticiones = [p for p in self.peticiones if not p.atendida]
