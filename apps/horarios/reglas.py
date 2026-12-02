import logging
from abc import ABC, abstractmethod

from django.core.exceptions import ValidationError

from .models import Horario

logger = logging.getLogger(__name__)


class ReglaAsignacion(ABC):
    """Contrato: toda regla recibe el horario y los datos de la sesión."""

    @abstractmethod
    def validar(self, horario, datos):
        """Lanza ValidationError si la asignación no es válida."""


class HorarioEditable(ReglaAsignacion):
    def validar(self, horario, datos):
        if horario.estado == Horario.Estado.PUBLICADO:
            raise ValidationError("No se puede modificar un horario publicado.")


class HorasCoherentes(ReglaAsignacion):
    def validar(self, horario, datos):
        if datos.hora_inicio >= datos.hora_fin:
            raise ValidationError(
                "La hora de inicio debe ser menor que la hora de fin."
            )


class AulaObligatoria(ReglaAsignacion):
    def validar(self, horario, datos):
        if not datos.aula or not datos.aula.strip():
            raise ValidationError("Una sesión presencial necesita aula.")


class EnlaceObligatorio(ReglaAsignacion):
    """En modalidad virtual, el campo aula guarda el enlace de la reunión."""

    def validar(self, horario, datos):
        if not datos.aula or not datos.aula.startswith("http"):
            raise ValidationError(
                "Una sesión virtual necesita un enlace que empiece con http."
            )


class ReglaRegistrada(ReglaAsignacion):
    """Patrón Decorator: envuelve una regla y registra cuando rechaza."""

    def __init__(self, regla):
        self._regla = regla

    def validar(self, horario, datos):
        try:
            self._regla.validar(horario, datos)
        except ValidationError as error:
            logger.warning(
                "Regla %s rechazó la sesión de '%s' en el horario %s: %s",
                type(self._regla).__name__,
                datos.materia if datos else "-",
                horario.pk,
                error.messages,
            )
            raise


# Lista de reglas que se aplican por defecto
REGLAS_POR_DEFECTO = [HorarioEditable(), HorasCoherentes()]