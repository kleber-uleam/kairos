from datetime import datetime

from django.db.models import Count

from apps.conflictos.models import Conflicto
from apps.conflictos.patrones.clasificacion import PrioridadPorTipo
from apps.conflictos.services import conflictos
from apps.horarios.facade import horarios
from apps.horarios.models import SesionClase
from apps.horarios.selectors import por_estudiante
from apps.recursos.models import TipoAula
from apps.recursos.selectors import aulas, grupos_de

CREDITOS_MAX = 24


def _horas(sesiones) -> float:
    """Suma la duración de sesiones o franjas, en horas."""
    total = 0
    for item in sesiones:
        inicio = datetime.combine(datetime.min, item.hora_inicio)
        fin = datetime.combine(datetime.min, item.hora_fin)
        total += (fin - inicio).total_seconds() / 3600
    return round(total, 2)


def conflictos_pendientes(sesiones) -> int:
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
        "conflictos": conflictos_pendientes(sesiones),
    }


def resumen_estudiante(estudiante, periodo=None) -> dict:
    """Métricas del estudiante: créditos/horas, paralelo, materias y cruces."""
    grupos = list(grupos_de(estudiante, periodo))
    sesiones = list(por_estudiante(estudiante))
    materias = {materia for grupo in grupos for materia in grupo.materias.all()}
    return {
        "creditos": sum(materia.horas_semanales for materia in materias),
        "creditos_max": CREDITOS_MAX,
        "paralelo": grupos[0].codigo if grupos else "",
        "carrera": estudiante.carrera,
        "cruces": conflictos_pendientes(sesiones),
        "espacios": len({sesion.aula for sesion in sesiones}),
        "grupos": len(grupos),
    }


def _aulas_del_periodo(periodo=None):
    sesiones = SesionClase.objects.all()
    if periodo:
        sesiones = sesiones.filter(horario__periodo=periodo)
    return {aula.strip().casefold() for aula in sesiones.values_list("aula", flat=True)}


def _usadas(usadas, catalogo) -> int:
    codigos = {aula.codigo.strip().casefold() for aula in catalogo}
    return len(usadas & codigos)


def resumen_administrador(periodo=None) -> dict:
    """Totales del periodo y uso del catálogo de aulas."""
    sesiones = SesionClase.objects.all()
    if periodo:
        sesiones = sesiones.filter(horario__periodo=periodo)
    pendientes = conflictos.consultar(periodo=periodo,
                                      estado=Conflicto.Estado.PENDIENTE)
    por_tipo = {fila["tipo"]: fila["total"]
                for fila in pendientes.values("tipo").annotate(total=Count("pk"))}
    usadas = _aulas_del_periodo(periodo)
    teoricas = list(aulas(tipo=TipoAula.TEORICA, solo_activas=True))
    laboratorios = list(aulas(tipo=TipoAula.LABORATORIO, solo_activas=True))
    return {
        "sesiones": sesiones.count(),
        "conflictos_por_tipo": por_tipo,
        "aulas_teoricas": _usadas(usadas, teoricas),
        "aulas_teoricas_total": len(teoricas),
        "laboratorios": _usadas(usadas, laboratorios),
        "laboratorios_total": len(laboratorios),
    }


def conflictos_abiertos(periodo=None) -> list:
    """Conflictos pendientes con su prioridad y sugerencia, máximo seis."""
    clasificador = PrioridadPorTipo()
    pendientes = conflictos.consultar(periodo=periodo,
                                      estado=Conflicto.Estado.PENDIENTE)
    return [
        {"conflicto": conflicto,
         "prioridad": clasificador.prioridad(conflicto),
         "sugerencia": conflictos.sugerir(conflicto)}
        for conflicto in clasificador.ordenar(pendientes)[:6]
    ]
