from dataclasses import replace
from datetime import time
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from apps.horarios.models import Horario
from apps.horarios.services import DatosSesion, agregar_sesion, crear_horario


class ConflictosTest(TestCase):
    def setUp(self):
        self.profesor = get_user_model().objects.create_user(username='docente')
        self.horario = crear_horario(periodo='2026-2', nombre='Software')
        self.datos = DatosSesion('Programación', self.profesor, 'A', '101', 1,
                                 time(8), time(10))
        agregar_sesion(self.horario, self.datos)

    def test_tres_conflictos(self):
        nueva = replace(self.datos, materia='Redes', hora_inicio=time(9), hora_fin=time(11))
        with self.assertRaises(ValidationError) as error:
            agregar_sesion(self.horario, nueva)
        self.assertEqual(len(error.exception.messages), 3)
        self.assertEqual(self.horario.sesiones.count(), 1)

    def test_horas_consecutivas(self):
        agregar_sesion(self.horario, replace(self.datos, hora_inicio=time(10), hora_fin=time(12)))
        self.assertEqual(self.horario.sesiones.count(), 2)

    def test_otro_dia(self):
        agregar_sesion(self.horario, replace(self.datos, dia=2))

    def test_horas_invalidas(self):
        with self.assertRaises(ValidationError):
            agregar_sesion(self.horario, replace(self.datos, hora_fin=time(7)))

    def test_otro_horario_publicado(self):
        self.horario.estado = Horario.Estado.PUBLICADO
        self.horario.save()
        otro = crear_horario(periodo='2026-2', nombre='Otro')
        with self.assertRaises(ValidationError):
            agregar_sesion(otro, self.datos)

    def test_otro_periodo(self):
        self.horario.estado = Horario.Estado.PUBLICADO
        self.horario.save()
        otro = crear_horario(periodo='2027-1', nombre='Otro')
        agregar_sesion(otro, self.datos)
