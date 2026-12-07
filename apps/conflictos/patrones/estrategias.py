from abc import ABC, abstractmethod
from ..models import Conflicto
from apps.horarios.models import Horario


class EstrategiaConflicto(ABC):
    @property
    @abstractmethod
    def tipo(self):
        """Identificador del tipo de conflicto que detecta la estrategia."""

    @abstractmethod
    def detectar(self, horario, datos, sesion):
        """Devuelve un mensaje o None si no existe conflicto."""


def detalle(sesion):
    return (f'{sesion.materia} ({sesion.horario.nombre}), '
            f'{sesion.get_dia_display()} {sesion.hora_inicio:%H:%M}-{sesion.hora_fin:%H:%M}')


class ConflictoDocente(EstrategiaConflicto):
    tipo = Conflicto.Tipo.DOCENTE

    def detectar(self, horario, datos, sesion):
        if sesion.profesor_id == datos.profesor.pk:
            return f'Docente {datos.profesor}: ya tiene clase de {detalle(sesion)}.'


class ConflictoGrupo(EstrategiaConflicto):
    tipo = Conflicto.Tipo.GRUPO

    def detectar(self, horario, datos, sesion):
        grupo = datos.grupo.strip().casefold()
        if grupo and grupo == sesion.grupo.strip().casefold():
            return f'Grupo {datos.grupo}: tiene otra clase de {detalle(sesion)}.'


class ConflictoAula(EstrategiaConflicto):
    tipo = Conflicto.Tipo.AULA

    def detectar(self, horario, datos, sesion):
        if (horario.modalidad == sesion.horario.modalidad == Horario.Modalidad.PRESENCIAL
                and datos.aula.strip()
                and datos.aula.strip().casefold() == sesion.aula.strip().casefold()):
            return f'Aula {datos.aula}: ocupada por {detalle(sesion)}.'
