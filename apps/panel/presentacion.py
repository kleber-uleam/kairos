from datetime import datetime

from apps.conflictos.models import Conflicto
from apps.conflictos.services import conflictos
from apps.horarios.facade import horarios


def _horas(sesiones) -> float:
    """Suma la duración de sesiones o franjas, en horas."""
    total = 0
    for item in sesiones:
        inicio = datetime.combine(datetime.min, item.hora_inicio)
        fin = datetime.combine(datetime.min, item.hora_fin)
        total += (fin - inicio).total_seconds() / 3600
    return round(total, 2)


def _conflictos_pendientes(sesiones) -> int:
    ids = {sesion.pk for sesion in sesiones}
    if not ids:
        return 0
    pendientes = conflictos.consultar(estado=Conflicto.Estado.PENDIENTE)
    return sum(1 for conflicto in pendientes
               if conflicto.sesion_1_id in ids or conflicto.sesion_2_id in ids)


def resumen_docente(docente, periodo=None) -> dict:
    """Métricas del docente: carga, disponibilidad, materias y cruces."""
    sesiones = list(horarios.consultar("profesor", docente.pk))
    if periodo:
        sesiones = [s for s in sesiones if s.horario.periodo == periodo]
    return {
        "horas_asignadas": _horas(sesiones),
        "horas_preferentes": _horas(docente.disponibilidades.all()),
        "materias": len({sesion.materia for sesion in sesiones}),
        "grupos": len({sesion.grupo for sesion in sesiones}),
        "espacios": len({sesion.aula for sesion in sesiones}),
        "conflictos": _conflictos_pendientes(sesiones),
    }
