from abc import ABC, abstractmethod

from django.core.exceptions import ValidationError
from django.utils import timezone

from ..models import Conflicto


class EstadoConflicto(ABC):
    @abstractmethod
    def al_detectar(self, conflicto):
        """Devuelve los campos que cambiaron al detectar un cruce."""

    @abstractmethod
    def al_confirmar(self, conflicto):
        """Devuelve los campos que cambiaron tras verificar la solución."""


class Pendiente(EstadoConflicto):
    def al_detectar(self, conflicto):
        return []

    def al_confirmar(self, conflicto):
        conflicto.estado = Conflicto.Estado.RESUELTO
        conflicto.fecha_resolucion = timezone.now()
        return ['estado', 'fecha_resolucion']


class Resuelto(EstadoConflicto):
    def al_detectar(self, conflicto):
        conflicto.estado = Conflicto.Estado.PENDIENTE
        conflicto.fecha_resolucion = None
        return ['estado', 'fecha_resolucion']

    def al_confirmar(self, conflicto):
        return []


def estado_de(conflicto):
    estados = {Conflicto.Estado.PENDIENTE: Pendiente,
               Conflicto.Estado.RESUELTO: Resuelto}
    try:
        return estados[conflicto.estado]()
    except KeyError:
        raise ValidationError('Estado de conflicto desconocido.')
