from django.core.exceptions import ValidationError
from django.db import transaction

from .. import services
from ..models import Horario
from ..services import DatosSesion


class HorarioBuilder:
    """Construye un Horario con sus sesiones paso a paso (patrón Builder)."""

    def __init__(self):
        self._periodo = None
        self._nombre = None
        self._modalidad = Horario.Modalidad.PRESENCIAL
        self._sesiones = []
        self._publicar = False

    def con_periodo(self, periodo):
        self._periodo = periodo
        return self

    def con_nombre(self, nombre):
        self._nombre = nombre
        return self

    def con_modalidad(self, modalidad):
        self._modalidad = modalidad
        return self

    def agregar_sesion(self, *, materia, profesor, grupo, aula,
                       dia, hora_inicio, hora_fin):
        self._sesiones.append(
            DatosSesion(
                materia=materia, profesor=profesor, grupo=grupo, aula=aula,
                dia=dia, hora_inicio=hora_inicio, hora_fin=hora_fin,
            )
        )
        return self

    def publicado(self):
        self._publicar = True
        return self

    @transaction.atomic
    def construir(self):
        if not self._periodo or not self._nombre:
            raise ValidationError("El horario necesita periodo y nombre.")

        horario = services.crear_horario(
            periodo=self._periodo,
            nombre=self._nombre,
            modalidad=self._modalidad,
        )
        for datos in self._sesiones:
            services.agregar_sesion(horario, datos)  # reglas según modalidad
        if self._publicar:
            services.publicar_horario(horario)
        return horario