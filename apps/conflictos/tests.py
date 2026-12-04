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

    def test_registro_consulta_resolucion(self):
        from apps.conflictos.services import conflictos
        from apps.conflictos.models import Conflicto
        from apps.horarios.models import SesionClase
        # Simula datos importados que no pasaron por la validación.
        segunda = SesionClase.objects.create(horario=self.horario, materia='Redes',
            profesor=self.profesor, grupo='A', aula='101', dia=1,
            hora_inicio=time(9), hora_fin=time(11))
        self.assertEqual(len(conflictos.revisar(self.horario)), 3)
        self.assertEqual(len(conflictos.revisar(self.horario)), 3)
        self.assertEqual(Conflicto.objects.count(), 3)
        conflicto = conflictos.consultar(tipo='aula', estado='pendiente').get()
        with self.assertRaises(ValidationError):
            conflictos.resolver(conflicto)
        segunda.aula = '102'
        segunda.save(update_fields=['aula'])
        self.assertEqual(conflictos.resolver(conflicto).estado, 'resuelto')
        self.assertEqual(conflictos.consultar(estado='pendiente').count(), 2)

    def test_inyeccion(self):
        from apps.conflictos.services import DetectorConflictos
        from apps.conflictos.estrategias import ConflictoDocente
        class RepositorioPrueba:
            def cruces(self, horario, datos, excluir=None):
                return [horario.sesiones.first()]
        detector = DetectorConflictos(RepositorioPrueba(), [ConflictoDocente()])
        self.assertEqual(len(detector.detectar(self.horario, self.datos)), 1)
