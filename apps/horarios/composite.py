from abc import ABC, abstractmethod
from datetime import date, datetime


class ComponenteHorario(ABC):
    """Contrato común para una sesión y para un grupo de sesiones."""

    @abstractmethod
    def horas(self):
        """Devuelve la duración total en horas."""


class HojaSesion(ComponenteHorario):
    """Una sesión individual (hoja del árbol)."""

    def __init__(self, sesion):
        self._sesion = sesion

    def horas(self):
        inicio = datetime.combine(date.today(), self._sesion.hora_inicio)
        fin = datetime.combine(date.today(), self._sesion.hora_fin)
        return (fin - inicio).total_seconds() / 3600


class CompuestoSesiones(ComponenteHorario):
    """Un conjunto de componentes (puede contener otros compuestos)."""

    def __init__(self, nombre):
        self.nombre = nombre
        self._hijos = []

    def agregar(self, componente):
        self._hijos.append(componente)
        return self

    def horas(self):
        return sum(hijo.horas() for hijo in self._hijos)


def horas_por_dia(horario):
    """Devuelve {nombre del día: horas} usando el patrón Composite."""
    dias = {}
    for sesion in horario.sesiones.all():
        nombre = sesion.get_dia_display()
        dias.setdefault(nombre, CompuestoSesiones(nombre)).agregar(
            HojaSesion(sesion)
        )
    return {nombre: compuesto.horas() for nombre, compuesto in dias.items()}


def horas_totales(horario):
    total = CompuestoSesiones("total")
    for sesion in horario.sesiones.all():
        total.agregar(HojaSesion(sesion))
    return total.horas()