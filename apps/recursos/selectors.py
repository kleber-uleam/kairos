from dataclasses import dataclass
from datetime import datetime

from django.db.models import Count, Q

from apps.horarios.models import Horario, SesionClase
from apps.usuarios.models import Estudiante

from .models import Aula, GrupoEstudiante, Materia, TipoAula


# --------------------------------------------------------------------------
# Listados (lectura para el CRUD)
# --------------------------------------------------------------------------

def materias(semestre=None, solo_activas=False, buscar=None):
    consulta = Materia.objects.annotate(total_docentes=Count("docentes", distinct=True))
    if buscar:
        consulta = consulta.filter(Q(codigo__icontains=buscar) | Q(nombre__icontains=buscar))
    if semestre:
        consulta = consulta.filter(semestre=semestre)
    if solo_activas:
        consulta = consulta.filter(activa=True)
    return consulta


def aulas(tipo=None, solo_activas=False):
    consulta = Aula.objects.select_related("aulateorica", "aulalaboratorio")
    if tipo:
        consulta = consulta.filter(tipo=tipo)
    if solo_activas:
        consulta = consulta.filter(activa=True)
    return consulta


def grupos(periodo=None, semestre=None):
    consulta = GrupoEstudiante.objects.annotate(
        total_estudiantes=Count("estudiantes", distinct=True),
        total_materias=Count("materias", distinct=True),
    )
    if periodo:
        consulta = consulta.filter(periodo=periodo)
    if semestre:
        consulta = consulta.filter(semestre=semestre)
    return consulta


def periodos():
    return (GrupoEstudiante.objects.order_by("-periodo")
            .values_list("periodo", flat=True).distinct())


def periodo_activo():
    """Periodo vigente: el publicado más reciente; si aún no hay horarios
    publicados, el último con horarios y, en su defecto, el último con grupos."""
    publicados = Horario.objects.filter(estado=Horario.Estado.PUBLICADO)
    return (publicados.order_by("-periodo").values_list("periodo", flat=True).first()
            or Horario.objects.order_by("-periodo").values_list("periodo", flat=True).first()
            or periodos().first())


def estudiantes_disponibles(grupo):
    """Estudiantes del mismo semestre que aún no tienen grupo en ese periodo."""
    return (Estudiante.objects.filter(semestre=grupo.semestre)
            .exclude(grupos__periodo=grupo.periodo)
            .order_by("last_name", "username"))


def materias_disponibles(grupo):
    """Materias activas del semestre del grupo en las que aún no está inscrito."""
    return (Materia.objects.filter(semestre=grupo.semestre, activa=True)
            .exclude(pk__in=grupo.materias.values("pk")))


def grupos_de(estudiante, periodo=None):
    """Grupos a los que pertenece un estudiante (para consultar su horario)."""
    consulta = GrupoEstudiante.objects.filter(estudiantes=estudiante)
    if periodo:
        consulta = consulta.filter(periodo=periodo)
    return consulta


# --------------------------------------------------------------------------
# Reportes
# --------------------------------------------------------------------------

def _sesiones_publicadas(periodo=None):
    consulta = SesionClase.objects.filter(horario__estado=Horario.Estado.PUBLICADO)
    if periodo:
        consulta = consulta.filter(horario__periodo=periodo)
    return consulta


def sesiones_de_aula(aula, periodo=None):
    """Sesiones de horarios publicados que se dictan en el aula."""
    return [s for s in _sesiones_publicadas(periodo).select_related("horario")
            if s.aula.strip().casefold() == aula.codigo.casefold()]


def aulas_libres(dia, inicio, fin, periodo=None, tipo=None, capacidad_minima=None):
    """Aulas activas sin sesiones que se crucen con ese día y horario.

    Con periodo se revisan todos los horarios del periodo (también borradores,
    porque se usa al planificar); sin periodo, solo los publicados.
    """
    sesiones = SesionClase.objects.filter(dia=dia, hora_inicio__lt=fin, hora_fin__gt=inicio)
    if periodo:
        sesiones = sesiones.filter(horario__periodo=periodo)
    else:
        sesiones = sesiones.filter(horario__estado=Horario.Estado.PUBLICADO)
    ocupadas = {s.aula.strip().casefold() for s in sesiones}
    libres = [aula.especializado() for aula in aulas(tipo=tipo, solo_activas=True)
              if aula.codigo.casefold() not in ocupadas]
    if capacidad_minima:
        # capacidad_efectiva es polimórfica: en laboratorios cuenta los equipos
        libres = [aula for aula in libres if aula.capacidad_efectiva() >= capacidad_minima]
    return libres


def _horas(sesiones):
    """Suma la duración de una lista de sesiones, en horas."""
    total = 0
    for sesion in sesiones:
        inicio = datetime.combine(datetime.min, sesion.hora_inicio)
        fin = datetime.combine(datetime.min, sesion.hora_fin)
        total += (fin - inicio).total_seconds() / 3600
    return round(total, 2)


# Horas en que se puede dar clase en la semana: 07:00-21:00, lunes a sábado
HORAS_SEMANA = 14 * 6


@dataclass(frozen=True)
class FilaReporteAula:
    aula: object
    descripcion: str
    capacidad_efectiva: int
    sesiones: int
    horas_ocupadas: float

    @property
    def ocupacion(self):
        """Porcentaje de la semana en que el aula tiene clases."""
        return round(self.horas_ocupadas * 100 / HORAS_SEMANA, 1)


@dataclass(frozen=True)
class FilaReporteMateria:
    materia: object
    grupos_inscritos: int
    horas_requeridas: int
    horas_programadas: float
    docentes: int = 0

    @property
    def estado(self):
        if self.horas_requeridas == 0:
            return "sin grupos"
        if self.horas_programadas == self.horas_requeridas:
            return "completa"
        if self.horas_programadas > self.horas_requeridas:
            return "excedida"
        return "incompleta"


@dataclass(frozen=True)
class FilaReporteGrupo:
    grupo: object
    estudiantes: int
    ocupacion: int          # porcentaje del cupo
    materias: int
    horas_requeridas: int
    horas_programadas: float


def reporte_aulas(periodo=None, tipo=None):
    """Uso de cada aula en los horarios publicados."""
    sesiones = list(_sesiones_publicadas(periodo))
    filas = []
    for aula in aulas(tipo=tipo):
        aula = aula.especializado()
        propias = [s for s in sesiones
                   if s.aula.strip().casefold() == aula.codigo.casefold()]
        filas.append(FilaReporteAula(
            aula=aula,
            descripcion=aula.describir(),          # polimorfismo
            capacidad_efectiva=aula.capacidad_efectiva(),
            sesiones=len(propias),
            horas_ocupadas=_horas(propias),
        ))
    return filas


def reporte_materias(periodo=None, semestre=None, sin_docente=False):
    """Compara las horas semanales de cada materia con las programadas.

    Con ``sin_docente`` solo lista las materias que nadie puede dictar todavía.
    """
    sesiones = list(_sesiones_publicadas(periodo))
    filas = []
    consulta = materias(semestre=semestre).prefetch_related("grupos")
    if sin_docente:
        consulta = consulta.filter(total_docentes=0)
    for materia in consulta:
        nombres = {materia.nombre.casefold(), materia.codigo.casefold()}
        propias = [s for s in sesiones if s.materia.strip().casefold() in nombres]
        grupos_materia = [g for g in materia.grupos.all()
                          if not periodo or g.periodo == periodo]
        filas.append(FilaReporteMateria(
            materia=materia,
            grupos_inscritos=len(grupos_materia),
            horas_requeridas=materia.horas_semanales * len(grupos_materia),
            horas_programadas=_horas(propias),
            docentes=materia.total_docentes,
        ))
    return filas


def reporte_grupos(periodo=None):
    """Ocupación y carga horaria de cada grupo."""
    sesiones = list(_sesiones_publicadas(periodo).select_related("horario"))
    filas = []
    for grupo in grupos(periodo=periodo).prefetch_related("materias"):
        propias = [s for s in sesiones
                   if s.horario.periodo == grupo.periodo
                   and s.grupo.strip().casefold() == grupo.codigo.casefold()]
        filas.append(FilaReporteGrupo(
            grupo=grupo,
            estudiantes=grupo.total_estudiantes,
            ocupacion=round(grupo.total_estudiantes * 100 / grupo.cupo) if grupo.cupo else 0,
            materias=grupo.total_materias,
            horas_requeridas=sum(m.horas_semanales for m in grupo.materias.all()),
            horas_programadas=_horas(propias),
        ))
    return filas


@dataclass(frozen=True)
class FilaReporteMatricula:
    grupo: object
    estudiante: object


def reporte_matricula(periodo=None, semestre=None):
    """Una fila por estudiante matriculado, ordenado por grupo y apellido."""
    filas = []
    for grupo in grupos(periodo=periodo, semestre=semestre).prefetch_related("estudiantes"):
        for estudiante in sorted(grupo.estudiantes.all(),
                                 key=lambda e: (e.last_name.casefold(), e.username)):
            filas.append(FilaReporteMatricula(grupo=grupo, estudiante=estudiante))
    return filas


def resumen():
    """Totales para la portada del módulo."""
    return {
        "materias": Materia.objects.filter(activa=True).count(),
        "aulas": Aula.objects.filter(activa=True).count(),
        "laboratorios": Aula.objects.filter(activa=True, tipo=TipoAula.LABORATORIO).count(),
        "grupos": GrupoEstudiante.objects.count(),
    }




def avisos():
    """Cosas que conviene revisar antes de armar horarios, como (clave, texto)."""
    lista = []
    sin_materias = GrupoEstudiante.objects.filter(materias__isnull=True).count()
    if sin_materias:
        lista.append(("grupos_sin_materias", f"{sin_materias} grupo(s) sin materias inscritas."))
    sin_docente = Materia.objects.filter(activa=True, docentes__isnull=True).count()
    if sin_docente:
        lista.append(("materias_sin_docente",
                      f"{sin_docente} materia(s) activas sin docente capacitado."))
    inactivas = Aula.objects.filter(activa=False).count()
    if inactivas:
        lista.append(("aulas_inactivas", f"{inactivas} aula(s) desactivadas."))
    llenos = sum(1 for g in grupos() if g.cupo and g.total_estudiantes >= g.cupo)
    if llenos:
        lista.append(("grupos_llenos", f"{llenos} grupo(s) con el cupo lleno."))
    return lista
