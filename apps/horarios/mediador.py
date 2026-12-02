from django.core.exceptions import ValidationError

from . import services
from .observadores import eventos_horario


class MediadorPublicacion:
    """Patrón Mediator: coordina los pasos de publicar un horario."""

    def publicar(self, horario):
        self._verificar(horario)
        services.publicar_horario(horario)
        eventos_horario.notificar("horario_publicado", horario)
        return horario

    def _verificar(self, horario):
        # Un profesor no puede tener dos sesiones a la misma hora el mismo día.
        sesiones = list(horario.sesiones.all())
        for i, a in enumerate(sesiones):
            for b in sesiones[i + 1:]:
                if (
                    a.profesor_id == b.profesor_id
                    and a.dia == b.dia
                    and a.hora_inicio < b.hora_fin
                    and b.hora_inicio < a.hora_fin
                ):
                    raise ValidationError(
                        f"El profesor tiene sesiones que se cruzan el "
                        f"{a.get_dia_display()}."
                    )