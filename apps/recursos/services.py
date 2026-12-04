from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from apps.horarios.models import SesionClase

from .models import AulaLaboratorio, AulaTeorica, TipoAula

# --------------------------------------------------------------------------
# Fábrica de aulas: según el tipo crea la subclase correcta
# --------------------------------------------------------------------------

CLASES_AULA = {
    TipoAula.TEORICA: AulaTeorica,
    TipoAula.LABORATORIO: AulaLaboratorio,
}


def clase_aula(tipo):
    try:
        return CLASES_AULA[tipo]
    except KeyError:
        raise ValidationError(f"Tipo de aula no válido: {tipo}")


def crear_aula(tipo, **datos):
    return clase_aula(tipo).objects.create(**datos)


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
def integrar(grupo, estudiante):
    grupo.integrar(estudiante)
    return grupo


@transaction.atomic
def retirar(grupo, estudiante):
    grupo.retirar(estudiante)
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


def desinscribir_grupo(grupo, materia):
    if not grupo.materias.filter(pk=materia.pk).exists():
        raise ValidationError(f"El grupo no está inscrito en {materia.codigo}.")
    grupo.materias.remove(materia)
    return grupo

