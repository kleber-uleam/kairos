from abc import ABC, abstractmethod

from apps.conflictos.models import Conflicto


class ClasificadorPrioridad(ABC):
    """Contrato: traduce un conflicto a una prioridad legible."""

    @abstractmethod
    def prioridad(self, conflicto) -> str:
        ...


class PrioridadPorTipo(ClasificadorPrioridad):
    """Prioridad según el tipo de cruce; los choques de docente y grupo pesan más."""

    PESOS = {"alta": 0, "media": 1, "baja": 2}
    POR_TIPO = {
        Conflicto.Tipo.DOCENTE: "alta",
        Conflicto.Tipo.GRUPO: "alta",
        Conflicto.Tipo.AULA: "media",
    }

    def prioridad(self, conflicto) -> str:
        return self.POR_TIPO.get(conflicto.tipo, "baja")

    def ordenar(self, conflictos) -> list:
        """Ordena por prioridad y, dentro de cada una, por detección reciente."""
        recientes = sorted(conflictos,
                           key=lambda conflicto: _fecha(conflicto), reverse=True)
        return sorted(recientes, key=lambda conflicto: self.PESOS[self.prioridad(conflicto)])


def _fecha(conflicto) -> str:
    return (conflicto.fecha_deteccion.isoformat()
            if conflicto.fecha_deteccion else "")
