from datetime import time
from typing import Protocol, runtime_checkable


@runtime_checkable
class Autenticable(Protocol):
    """Todo usuario del sistema expone sus permisos."""
    def permisos_del_rol(self) -> list[str]: ...


@runtime_checkable
class GestionaDisponibilidad(Protocol):
    """Solo el docente la implementa (principio I)."""
    def agregar_disponibilidad(self, dia: int, inicio: time, fin: time): ...
    def esta_disponible(self, dia: int, hora: time) -> bool: ...