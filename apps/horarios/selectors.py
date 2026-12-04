from django.db.models import Count

from .models import Horario, SesionClase


def _publicadas():
    return (
        SesionClase.objects
        .filter(horario__estado=Horario.Estado.PUBLICADO)
        .select_related("horario", "profesor")
        .order_by("dia", "hora_inicio")
    )


def por_grupo(grupo):
    return _publicadas().filter(grupo=grupo)


def por_aula(aula):
    return _publicadas().filter(aula=aula)


def por_profesor(valor):
    """Sesiones del docente; acepta su id o su nombre de usuario."""
    filtro = ({"profesor_id": valor} if str(valor).isdigit()
              else {"profesor__username": valor})
    return _publicadas().filter(**filtro)


def listado(periodo=None):
    """Horarios con su número de sesiones, del más reciente al más antiguo."""
    consulta = Horario.objects.annotate(total_sesiones=Count("sesiones"))
    if periodo:
        consulta = consulta.filter(periodo=periodo)
    return consulta.order_by("-creado_en")


def por_estudiante(estudiante):
    """Sesiones de los grupos del estudiante (el grupo de la sesión es texto)."""
    codigos = [grupo.codigo for grupo in estudiante.grupos.all()]
    return _publicadas().filter(grupo__in=codigos)