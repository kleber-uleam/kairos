from dataclasses import dataclass
from datetime import time

from django.core.exceptions import ValidationError
from django.db import transaction

from .fabricas import obtener_fabrica
from .models import Horario, SesionClase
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
    return