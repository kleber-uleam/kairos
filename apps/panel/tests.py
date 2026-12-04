from django.test import TestCase
from django.urls import reverse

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
