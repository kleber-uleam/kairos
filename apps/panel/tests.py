from datetime import time
from types import SimpleNamespace

from django.test import TestCase
from django.urls import reverse

from apps.horarios.models import Horario, SesionClase
from apps.horarios.presentacion import matriz
from apps.panel.presentacion import resumen_docente
from apps.recursos.models import Materia
from apps.usuarios.models import Administrador, Docente, Estudiante


class RutasPanelTest(TestCase):
    def test_panel_administrador_existe(self):
        self.client.force_login(Administrador.objects.create_user(
            username="admin", password="x"))
        self.assertEqual(self.client.get(reverse("panel_administrador")).status_code, 200)

    def test_panel_docente_existe(self):
        self.client.force_login(Docente.objects.create_user(username="doc", password="x"))
        self.assertEqual(self.client.get(reverse("panel_docente")).status_code, 200)

    def test_panel_estudiante_existe(self):
        self.client.force_login(Estudiante.objects.create_user(username="est", password="x"))
        self.assertEqual(self.client.get(reverse("panel_estudiante")).status_code, 200)

    def test_panel_anonimo_redirige_al_login(self):
        respuesta = self.client.get(reverse("panel_estudiante"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn("/usuarios/login/", respuesta["Location"])


class PanelDocenteTest(TestCase):
    def setUp(self):
        self.docente = Docente.objects.create_user(username="doc", password="x")
        self.otro = Docente.objects.create_user(username="otro")
        self.horario = Horario.objects.create(
            periodo="2026-2", nombre="Horario 2026-2",
            estado=Horario.Estado.PUBLICADO)
        for materia in ("Sistemas Distribuidos", "Compiladores"):
            Materia.objects.create(codigo=materia[:5], nombre=materia,
                                   semestre=6, horas_semanales=4)
        SesionClase.objects.create(horario=self.horario, materia="Sistemas Distribuidos",
                                   profesor=self.docente, grupo="6A", aula="A-101",
                                   dia=1, hora_inicio=time(7), hora_fin=time(9))
        SesionClase.objects.create(horario=self.horario, materia="Sistemas Distribuidos",
                                   profesor=self.docente, grupo="6A", aula="A-101",
                                   dia=2, hora_inicio=time(9), hora_fin=time(11))
        SesionClase.objects.create(horario=self.horario, materia="Compiladores",
                                   profesor=self.otro, grupo="6B", aula="A-102",
                                   dia=3, hora_inicio=time(7), hora_fin=time(9))

    def test_resumen_cuenta_horas_y_materias(self):
        resumen = resumen_docente(self.docente)
        self.assertEqual(resumen["horas_asignadas"], 4)
        self.assertEqual(resumen["materias"], 1)
        self.assertEqual(resumen["espacios"], 1)

    def test_horas_preferentes_suma_la_disponibilidad(self):
        self.docente.agregar_disponibilidad(1, time(7), time(13))
        self.assertEqual(resumen_docente(self.docente)["horas_preferentes"], 6)

    def test_panel_muestra_su_materia(self):
        self.client.force_login(self.docente)
        respuesta = self.client.get(reverse("panel_docente"))
        self.assertContains(respuesta, "Sistemas Distribuidos")
        self.assertNotContains(respuesta, "Compiladores")


class MatrizTest(TestCase):
    def test_ubica_la_sesion_en_su_franja_y_dia(self):
        sesion = SimpleNamespace(dia=1, hora_inicio=time(8), hora_fin=time(10),
                                 materia="Programación OO", grupo="3A", aula="LAB-1")
        fila = matriz([sesion])[0]
        self.assertEqual(fila["etiqueta"], "07:00 - 09:00")
        self.assertEqual(len(fila["celdas"][0]["sesiones"]), 1)

    def test_matriz_incluye_sesion_fuera_de_franja(self):
        # Review Focus 4: 21:00-23:00 no puede desaparecer del total.
        sesion = SimpleNamespace(dia=6, hora_inicio=time(21), hora_fin=time(23),
                                 materia="Compiladores", grupo="7A", aula="A-201")
        filas = matriz([sesion])
        self.assertIn("21:00 - 23:00", [f["etiqueta"] for f in filas])
