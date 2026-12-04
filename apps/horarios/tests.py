from datetime import time

from django.test import TestCase
from django.urls import reverse

from apps.recursos.models import GrupoEstudiante
from apps.usuarios.models import Docente, Estudiante

from .facade import horarios
from .models import Horario, SesionClase
from .selectors import por_estudiante, por_profesor


class BaseHorario(TestCase):
    def setUp(self):
        self.grupo = GrupoEstudiante.objects.create(
            periodo="2026-2", semestre=3, paralelo="a", cupo=30)
        self.estudiante = Estudiante.objects.create_user(username="est", semestre=3)
        self.grupo.estudiantes.add(self.estudiante)
        self.horario = Horario.objects.create(
            periodo="2026-2", nombre="Horario 2026-2",
            estado=Horario.Estado.PUBLICADO)
        docente = Docente.objects.create_user(username="doc")
        for dia in (1, 2):
            SesionClase.objects.create(
                horario=self.horario, materia="Programación OO", profesor=docente,
                grupo="3A", aula="LAB-1", dia=dia,
                hora_inicio=time(7), hora_fin=time(9))
        SesionClase.objects.create(
            horario=self.horario, materia="Compiladores", profesor=docente,
            grupo="4A", aula="A-101", dia=3,
            hora_inicio=time(7), hora_fin=time(9))


class SelectoresTest(BaseHorario):
    def test_por_estudiante_devuelve_las_sesiones_de_su_grupo(self):
        sesiones = por_estudiante(self.estudiante)   # grupo 3A
        self.assertEqual(sesiones.count(), 2)

    def test_por_estudiante_sin_grupo_no_falla(self):
        sin_grupo = Estudiante.objects.create_user(username="solo")
        self.assertEqual(por_estudiante(sin_grupo).count(), 0)


class VistasHorarioTest(BaseHorario):
    def test_lista_carga(self):
        self.assertEqual(self.client.get(reverse("horarios:lista")).status_code, 200)

    def test_rejilla_muestra_materias(self):
        respuesta = self.client.get(reverse("horarios:rejilla", args=[self.horario.pk]))
        self.assertContains(respuesta, "Programación OO")


class ConsultasTest(TestCase):
    def setUp(self):
        self.docente = Docente.objects.create_user(username="docente")
        self.grupo = GrupoEstudiante.objects.create(
            periodo="2026-2", semestre=3, paralelo="a", cupo=30)
        self.estudiante = Estudiante.objects.create_user(username="est", semestre=3)
        self.grupo.estudiantes.add(self.estudiante)
        self.horario = Horario.objects.create(
            periodo="2026-2", nombre="Horario 2026-2",
            estado=Horario.Estado.PUBLICADO)
        for dia in (1, 2):
            SesionClase.objects.create(
                horario=self.horario, materia="Programación OO",
                profesor=self.docente, grupo="3A", aula="LAB-1", dia=dia,
                hora_inicio=time(7), hora_fin=time(9))

    def test_por_profesor_acepta_username(self):
        self.assertEqual(por_profesor("docente").count(), 2)

    def test_facade_consulta_estudiante(self):
        self.assertEqual(horarios.consultar("estudiante", self.estudiante).count(), 2)

    def test_facade_rechaza_tipo_desconocido(self):
        with self.assertRaises(ValueError):
            horarios.consultar("docentes", "x")

    def test_vista_consulta_filtra_por_grupo(self):
        respuesta = self.client.get(reverse("horarios:consulta"),
                                    {"tipo": "grupo", "valor": "3A"})
        self.assertContains(respuesta, "Programación OO")

    def test_vista_consulta_sin_parametros_muestra_formulario(self):
        self.assertEqual(self.client.get(reverse("horarios:consulta")).status_code, 200)
