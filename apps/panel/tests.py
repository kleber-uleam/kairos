from datetime import time
from types import SimpleNamespace

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.horarios.models import Horario, SesionClase
from apps.horarios.presentacion import matriz
from apps.conflictos.models import Conflicto
from apps.panel.presentacion import (resumen_administrador, resumen_docente,
                                     resumen_estudiante)
from apps.notificaciones.models import Notificacion
from apps.recursos.models import (Aula, AulaLaboratorio, AulaTeorica,
                                  GrupoEstudiante, Materia)
from apps.usuarios.models import Administrador, Docente, Estudiante, Usuario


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


class PanelEstudianteTest(TestCase):
    def setUp(self):
        self.grupo = GrupoEstudiante.objects.create(
            periodo="2026-2", semestre=6, paralelo="a", cupo=40)
        for codigo, nombre, horas in (
                ("SD-601", "Sistemas Distribuidos", 4),
                ("ARQ-602", "Arquitectura de Software", 3)):
            self.grupo.materias.add(Materia.objects.create(
                codigo=codigo, nombre=nombre, semestre=6, horas_semanales=horas))
        self.estudiante = Estudiante.objects.create_user(
            username="est", password="x", semestre=6,
            carrera="Ingeniería en Sistemas")
        self.grupo.estudiantes.add(self.estudiante)
        horario = Horario.objects.create(periodo="2026-2", nombre="Horario 2026-2",
                                         estado=Horario.Estado.PUBLICADO)
        SesionClase.objects.create(
            horario=horario, materia="Sistemas Distribuidos",
            profesor=Docente.objects.create_user(username="doc2"),
            grupo="6A", aula="A-101", dia=1,
            hora_inicio=time(7), hora_fin=time(9))

    def test_resumen_suma_creditos_de_sus_materias(self):
        self.assertEqual(resumen_estudiante(self.estudiante)["creditos"], 7)

    def test_panel_muestra_las_sesiones_de_su_grupo(self):
        self.client.force_login(self.estudiante)
        respuesta = self.client.get(reverse("panel_estudiante"))
        self.assertContains(respuesta, "Sistemas Distribuidos")

    def test_panel_estudiante_sin_grupo_muestra_vacio(self):
        # Review Focus 2
        self.client.force_login(Estudiante.objects.create_user(username="solo"))
        respuesta = self.client.get(reverse("panel_estudiante"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Aún no tienes un grupo")


class PanelAdministradorTest(TestCase):
    def setUp(self):
        self.admin = Administrador.objects.create_user(username="admin", password="x")
        self.estudiante = Estudiante.objects.create_user(username="est")
        for codigo in ("A-101", "A-201"):
            AulaTeorica.objects.create(codigo=codigo, capacidad=40)
        AulaLaboratorio.objects.create(codigo="L-302", capacidad=30,
                                       numero_equipos=20)
        self.horario = Horario.objects.create(periodo="2026-2", nombre="Horario 2026-2")
        docente = Docente.objects.create_user(username="doc3")
        self.sesion_1 = SesionClase.objects.create(
            horario=self.horario, materia="Redes", profesor=docente, grupo="6A",
            aula="A-101", dia=1, hora_inicio=time(7), hora_fin=time(9))
        self.sesion_2 = SesionClase.objects.create(
            horario=self.horario, materia="Redes", profesor=docente, grupo="6B",
            aula="A-101", dia=1, hora_inicio=time(8), hora_fin=time(10))
        SesionClase.objects.create(
            horario=self.horario, materia="Redes", profesor=docente, grupo="6A",
            aula="L-302", dia=2, hora_inicio=time(7), hora_fin=time(9))
        Conflicto.objects.create(sesion_1=self.sesion_1, sesion_2=self.sesion_2,
                                 tipo="aula", descripcion="Dos clases en A-101")

    def test_resumen_cuenta_sesiones_del_periodo(self):
        self.assertEqual(resumen_administrador("2026-2")["sesiones"], 3)

    def test_resumen_separa_teoricas_de_laboratorios(self):
        self.assertEqual(resumen_administrador()["aulas_teoricas_total"], 2)
        self.assertEqual(resumen_administrador()["laboratorios_total"], 1)

    def test_panel_lista_conflictos_pendientes(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get(reverse("panel_administrador"))
        self.assertContains(respuesta, "Cruces detectados")

    def test_panel_administrador_prohibe_a_estudiante(self):
        self.client.force_login(self.estudiante)
        self.assertEqual(self.client.get(reverse("panel_administrador")).status_code, 302)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class CargarDemoTest(TestCase):
    def test_crea_los_tres_roles(self):
        call_command("cargar_demo", verbosity=0)
        self.assertTrue(Administrador.objects.exists())
        self.assertTrue(Docente.objects.exists())
        self.assertTrue(Estudiante.objects.exists())

    def test_es_idempotente(self):
        call_command("cargar_demo", verbosity=0)
        antes = (Usuario.objects.count(), SesionClase.objects.count(), Aula.objects.count())
        call_command("cargar_demo", verbosity=0)
        despues = (Usuario.objects.count(), SesionClase.objects.count(), Aula.objects.count())
        self.assertEqual(antes, despues)

    def test_crea_conflictos_pendientes_resolubles(self):
        call_command("cargar_demo", verbosity=0)
        self.assertGreater(Conflicto.objects.filter(estado="pendiente").count(), 0)

    def test_crea_notificaciones(self):
        call_command("cargar_demo", verbosity=0)
        self.assertTrue(Notificacion.objects.exists())

    def test_limpiar_reinicia_los_datos_del_demo(self):
        call_command("cargar_demo", verbosity=0)
        esperado = SesionClase.objects.count()
        SesionClase.objects.all().delete()
        call_command("cargar_demo", "--limpiar", verbosity=0)
        self.assertEqual(SesionClase.objects.count(), esperado)
