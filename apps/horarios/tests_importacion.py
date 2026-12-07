from datetime import time

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from . import services
from .models import Horario
from .patrones.importacion import importar_archivo
from .services import DatosSesion


class ImportacionTest(TestCase):
    def setUp(self):
        get_user_model().objects.create_user(
            username="profe_imp", password="x12345678"
        )

    def archivo(self, nombre, texto):
        return SimpleUploadedFile(nombre, texto.encode("utf-8"))

    def test_importa_csv(self):
        texto = (
            "asignatura,docente,paralelo,espacio,dia,desde,hasta\n"
            "Redes,profe_imp,C1,101,martes,08:00,10:00\n"
        )
        h = importar_archivo(
            self.archivo("h.csv", texto), periodo="2027-1", nombre="Imp CSV"
        )
        self.assertEqual(h.sesiones.count(), 1)

    def test_importa_json(self):
        texto = (
            '[{"asignatura": "Redes", "docente": "profe_imp", "paralelo": "C1",'
            ' "espacio": "101", "dia": "martes", "desde": "08:00",'
            ' "hasta": "10:00"}]'
        )
        h = importar_archivo(
            self.archivo("h.json", texto), periodo="2027-1", nombre="Imp JSON"
        )
        self.assertEqual(h.sesiones.count(), 1)

    def test_formato_no_soportado(self):
        with self.assertRaises(ValidationError):
            importar_archivo(
                self.archivo("h.xlsx", "x"), periodo="2027-1", nombre="X"
            )

    def test_archivo_vacio_se_rechaza(self):
        with self.assertRaises(ValidationError):
            importar_archivo(
                self.archivo("h.csv", "asignatura,docente,paralelo,espacio,dia,desde,hasta\n"),
                periodo="2027-1", nombre="Vacio",
            )


class AccesoVistasArchivosTest(TestCase):
    def setUp(self):
        usuario = get_user_model()
        self.docente = usuario.objects.create_user(
            username="docente_v", password="x12345678",
            rol=usuario.Rol.DOCENTE,
        )
        self.admin = usuario.objects.create_user(
            username="admin_v", password="x12345678",
            rol=usuario.Rol.ADMINISTRADOR,
        )
        self.horario = services.crear_horario(periodo="2027-1", nombre="Pub")
        services.agregar_sesion(
            self.horario,
            DatosSesion(
                materia="Mate", profesor=self.docente, grupo="A1", aula="101",
                dia=1, hora_inicio=time(8, 0), hora_fin=time(10, 0),
            ),
        )
        services.publicar_horario(self.horario)

    def test_importar_exige_administrador(self):
        self.client.force_login(self.docente)
        respuesta = self.client.get(reverse("horarios:importar"))
        self.assertNotEqual(respuesta.status_code, 200)

    def test_importar_sin_sesion_no_se_muestra(self):
        respuesta = self.client.get(reverse("horarios:importar"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("usuarios:login"), respuesta["Location"])

    def test_administrador_puede_importar(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get(reverse("horarios:importar"))
        self.assertEqual(respuesta.status_code, 200)

    def test_exportar_exige_sesion(self):
        respuesta = self.client.get(
            reverse("horarios:exportar", args=[self.horario.pk]),
            {"formato": "csv"},
        )
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("usuarios:login"), respuesta["Location"])

    def test_docente_puede_exportar(self):
        self.client.force_login(self.docente)
        respuesta = self.client.get(
            reverse("horarios:exportar", args=[self.horario.pk]),
            {"formato": "csv"},
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("Mate", respuesta.content.decode("utf-8"))

    def test_lista_muestra_importar_al_administrador(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get(reverse("horarios:lista"))
        self.assertContains(respuesta, reverse("horarios:importar"))

    def test_lista_oculta_importar_a_docente(self):
        self.client.force_login(self.docente)
        respuesta = self.client.get(reverse("horarios:lista"))
        self.assertNotContains(respuesta, reverse("horarios:importar"))
