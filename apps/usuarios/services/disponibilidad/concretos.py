from apps.usuarios.models import Docente
from .base import EstadoDisponibilidad

D = Docente.Disponibilidad


class Disponible(EstadoDisponibilidad):
    nombre = D.DISPONIBLE
    acepta_clases = True

    def transiciones_permitidas(self):
        return {D.NO_DISPONIBLE, D.LICENCIA}


class NoDisponible(EstadoDisponibilidad):
    nombre = D.NO_DISPONIBLE

    def transiciones_permitidas(self):
        return {D.DISPONIBLE, D.LICENCIA}


class EnLicencia(EstadoDisponibilidad):
    nombre = D.LICENCIA

    def transiciones_permitidas(self):
        return {D.DISPONIBLE}