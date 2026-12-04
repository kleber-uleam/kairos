from dataclasses import dataclass
from datetime import time

from django.core.exceptions import ValidationError
from django.db import transaction

from .fabricas import obtener_fabrica
from .models import Horario, SesionClase
from .patrones.estado_horario import estado_de
from .reglas import HorarioEditable


@dataclass(frozen=True)
class DatosSesion:
    materia: str
    profesor: object  # instancia del usuario profesor
    grupo: str
    aula: str
    dia: int
    hora_inicio: time
    hora_fin: time


def crear_horario(
    *, periodo, nombre, modalidad=Horario.Modalidad.PRESENCIAL
) -> Horario:
    """Crear horario por periodo y modalidad."""
    return Horario.objects.create(
        periodo=periodo, nombre=nombre, modalidad=modalidad
    )


def validar_asignacion(horario, datos, reglas=None):
    """Aplica las reglas de la modalidad del horario (Abstract Factory)."""
    if reglas is None:
        reglas = obtener_fabrica(horario.modalidad).crear_reglas()
    errores = []
    for regla in reglas:
        try:
            regla.validar(horario, datos)
        except ValidationError as error:
            errores.extend(error.messages)
    if errores:
        raise ValidationError(errores)


@transaction.atomic
def agregar_sesion(horario, datos, reglas=None) -> SesionClase:
    validar_asignacion(horario, datos, reglas)
    return SesionClase.objects.create(
        horario=horario,
        materia=datos.materia,
        profesor=datos.profesor,
        grupo=datos.grupo,
        aula=datos.aula,
        dia=datos.dia,
        hora_inicio=datos.hora_inicio,
        hora_fin=datos.hora_fin,
    )


def quitar_sesion(sesion):
    HorarioEditable().validar(sesion.horario, None)
    sesion.delete()


def publicar_horario(horario) -> Horario:
    if not estado_de(horario).puede_publicar():
        raise ValidationError("El horario ya está publicado.")
    if not horario.sesiones.exists():
        raise ValidationError("No se puede publicar un horario sin sesiones.")
    horario.estado = Horario.Estado.PUBLICADO
    horario.save(update_fields=["estado"])
    return horario


def crear_horario_completo(
    *, periodo, nombre, sesiones, modalidad=Horario.Modalidad.PRESENCIAL,
    publicar=False,
) -> Horario:
    """Crea un horario con todas sus sesiones usando el Builder."""
    from .builders import HorarioBuilder  # import local: evita ciclo

    builder = (
        HorarioBuilder()
        .con_periodo(periodo)
        .con_nombre(nombre)
        .con_modalidad(modalidad)
    )
    for datos in sesiones:
        builder.agregar_sesion(
            materia=datos.materia, profesor=datos.profesor,
            grupo=datos.grupo, aula=datos.aula, dia=datos.dia,
            hora_inicio=datos.hora_inicio, hora_fin=datos.hora_fin,
        )
    if publicar:
        builder.publicado()
    return builder.construir()


@transaction.atomic
def clonar_horario(horario, *, periodo, nombre) -> Horario:
    """Patrón Prototype: copia un horario y sus sesiones como borrador."""
    if Horario.objects.filter(periodo=periodo, nombre=nombre).exists():
        raise ValidationError("Ya existe un horario con ese periodo y nombre.")

    copia = Horario.objects.create(
        periodo=periodo, nombre=nombre, modalidad=horario.modalidad
    )
    for sesion in horario.sesiones.all():
        sesion.pk = None            # al quitar la clave, Django crea un registro nuevo
        sesion._state.adding = True
        sesion.horario = copia
        sesion.save()
    return copia