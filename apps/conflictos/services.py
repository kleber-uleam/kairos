from django.db.models import Q
from apps.horarios.models import Horario, SesionClase


def detectar_conflictos(horario, datos):
    """Devuelve todos los cruces con el borrador actual y horarios publicados."""
    if datos.hora_inicio >= datos.hora_fin:
        return []  # HorasCoherentes informa este error.

    sesiones = SesionClase.objects.filter(
        Q(horario=horario) | Q(horario__estado=Horario.Estado.PUBLICADO),
        horario__periodo=horario.periodo,
        dia=datos.dia,
        hora_inicio__lt=datos.hora_fin,
        hora_fin__gt=datos.hora_inicio,
    ).select_related('horario', 'profesor').order_by('hora_inicio', 'pk')

    conflictos = []
    for sesion in sesiones:
        detalle = (
            f'{sesion.materia} ({sesion.horario.nombre}), '
            f'{sesion.get_dia_display()} '
            f'{sesion.hora_inicio:%H:%M}-{sesion.hora_fin:%H:%M}'
        )
        if sesion.profesor_id == datos.profesor.pk:
            conflictos.append(f'Docente {datos.profesor}: ya tiene clase de {detalle}.')
        if sesion.grupo.strip().casefold() == datos.grupo.strip().casefold():
            conflictos.append(f'Grupo {datos.grupo}: tiene otra clase de {detalle}.')
        if (horario.modalidad == Horario.Modalidad.PRESENCIAL
                and sesion.horario.modalidad == Horario.Modalidad.PRESENCIAL
                and datos.aula.strip()
                and sesion.aula.strip().casefold() == datos.aula.strip().casefold()):
            conflictos.append(f'Aula {datos.aula}: ocupada por {detalle}.')
    return conflictos
