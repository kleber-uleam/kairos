from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from apps.horarios.models import SesionClase

from .models import GrupoEstudiante

from .patrones.fabrica_aulas import (  # noqa: F401
    CLASES_AULA,
    clase_aula,
    crear_aula,
)


# --------------------------------------------------------------------------
# CRUD: solo se agrega lógica donde hay reglas; el resto es guardar el modelo
# --------------------------------------------------------------------------

def guardar(objeto):
    """Valida y guarda cualquier recurso (materia, aula o grupo)."""
    objeto.full_clean()
    objeto.save()
    return objeto


def eliminar_materia(materia):
    usada = SesionClase.objects.filter(
        Q(materia__iexact=materia.nombre) | Q(materia__iexact=materia.codigo)
    ).exists()
    if usada:
        raise ValidationError(
            f"{materia.codigo} tiene sesiones en horarios; desactívala en lugar de eliminarla."
        )
    materia.delete()


def eliminar_aula(aula):
    if SesionClase.objects.filter(aula__iexact=aula.codigo).exists():
        raise ValidationError(
            f"El aula {aula.codigo} tiene sesiones en horarios; desactívala en lugar de eliminarla."
        )
    aula.delete()


def eliminar_grupo(grupo):
    if grupo.estudiantes.exists():
        raise ValidationError(
            f"El grupo {grupo.codigo} tiene estudiantes; retíralos antes de eliminarlo."
        )
    grupo.delete()


# --------------------------------------------------------------------------
# Matrícula
# --------------------------------------------------------------------------

@transaction.atomic
def integrar(grupo, estudiante, por=None):
    grupo.integrar(estudiante, por=por)
    return grupo


@transaction.atomic
def integrar_varios(grupo, estudiantes, por=None):
    """Integra a varios estudiantes; si alguno no cumple las reglas, no se integra ninguno."""
    errores = []
    for estudiante in estudiantes:
        try:
            grupo.integrar(estudiante, por=por)
        except ValidationError as error:
            errores.extend(error.messages)
    if errores:
        raise ValidationError(errores)
    return grupo


@transaction.atomic
def retirar(grupo, estudiante, por=None):
    grupo.retirar(estudiante, por=por)
    return grupo


@transaction.atomic
def inscribir_grupo(grupo, materias):
    """Inscribe al grupo en una o varias materias. Si una falla, no se guarda ninguna."""
    if not isinstance(materias, (list, tuple, set)) and not hasattr(materias, "model"):
        materias = [materias]
    errores = []
    for materia in materias:
        try:
            grupo.inscribir(materia)
        except ValidationError as error:
            errores.extend(error.messages)
    if errores:
        raise ValidationError(errores)
    return grupo


def inscribir_en_todas(grupo):
    """Inscribe al grupo en todas las materias activas de su semestre que le faltan."""
    from .selectors import materias_disponibles
    pendientes = list(materias_disponibles(grupo))
    if not pendientes:
        raise ValidationError(f"El grupo {grupo.codigo} ya está en todas las materias de su semestre.")
    inscribir_grupo(grupo, pendientes)
    return pendientes


def desinscribir_grupo(grupo, materia):
    if not grupo.materias.filter(pk=materia.pk).exists():
        raise ValidationError(f"El grupo no está inscrito en {materia.codigo}.")
    grupo.materias.remove(materia)
    return grupo



@transaction.atomic
def copiar_grupos(periodo_origen, periodo_destino):
    """Crea en el periodo destino los mismos paralelos (con sus materias).

    No copia estudiantes: la matrícula se hace de nuevo cada periodo.
    Los paralelos que ya existen en el destino se saltan.
    Devuelve (creados, omitidos).
    """
    if periodo_origen == periodo_destino:
        raise ValidationError("El periodo destino debe ser distinto del origen.")
    origen = GrupoEstudiante.objects.filter(periodo=periodo_origen).prefetch_related("materias")
    if not origen.exists():
        raise ValidationError(f"No hay grupos en el periodo {periodo_origen}.")
    creados, omitidos = 0, 0
    for grupo in origen:
        nuevo, es_nuevo = GrupoEstudiante.objects.get_or_create(
            periodo=periodo_destino, semestre=grupo.semestre, paralelo=grupo.paralelo,
            defaults={"jornada": grupo.jornada, "cupo": grupo.cupo},
        )
        if not es_nuevo:
            omitidos += 1
            continue
        nuevo.materias.set(grupo.materias.filter(activa=True))
        creados += 1
    return creados, omitidos
