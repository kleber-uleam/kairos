from abc import ABC, abstractmethod

from django.core.exceptions import ValidationError

from ..models import Horario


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


class SinConflictos(ReglaAsignacion):
    def validar(self, horario, datos):
        from apps.conflictos.services import detectar_conflictos

        conflictos = detectar_conflictos(horario, datos)
        if conflictos:
            raise ValidationError(conflictos)


# Lista de reglas que se aplican por defecto
REGLAS_POR_DEFECTO = [HorarioEditable(), HorasCoherentes(), SinConflictos()]