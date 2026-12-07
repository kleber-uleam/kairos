from datetime import time

from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse

from apps.notificaciones.models import Notificacion

from .decoradores import rol_requerido
from .models import Administrador, Docente, Estudiante, Usuario


class AccesoTest(TestCase):
    def test_login_redirige_al_panel_del_rol(self):
        casos = [("admin", Administrador, "panel_administrador"),
                 ("doc", Docente, "panel_docente"),
                 ("est", Estudiante, "panel_estudiante")]
        for nombre, clase, destino in casos:
            with self.subTest(rol=nombre):
                clase.objects.create_user(username=nombre, password="secreta123",
                                          estado=Usuario.Estado.ACTIVA)
                respuesta = self.client.post(reverse("usuarios:login"),
                    {"identificador": nombre, "password": "secreta123", "metodo": "password"})
                self.assertRedirects(respuesta, reverse(destino))

    def test_login_rechaza_cuenta_pendiente(self):
        Estudiante.objects.create_user(username="nuevo", password="secreta123")
        respuesta = self.client.post(reverse("usuarios:login"),
            {"identificador": "nuevo", "password": "secreta123", "metodo": "password"})
        self.assertContains(respuesta, "Tu cuenta aún no ha sido activada")

    def test_login_con_password_incorrecta_muestra_error(self):
        Estudiante.objects.create_user(username="est", password="secreta123")
        respuesta = self.client.post(reverse("usuarios:login"),
            {"identificador": "est", "password": "mal", "metodo": "password"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Credenciales inválidas")

    def test_registro_crea_un_estudiante(self):
        respuesta = self.client.post(reverse("usuarios:registro"), {
            "username": "nuevo", "email": "nuevo@uleam.edu.ec", "semestre": 3,
            "carrera": "Software", "password1": "secreta123", "password2": "secreta123"})
        self.assertEqual(respuesta.status_code, 302)
        estudiante = Estudiante.objects.get(username="nuevo")
        self.assertEqual((estudiante.semestre, estudiante.carrera), (3, "Software"))

    def test_registro_con_passwords_distintas_no_crea(self):
        self.client.post(reverse("usuarios:registro"), {
            "username": "nuevo",
            "password1": "secreta123", "password2": "otra123"})
        self.assertFalse(Usuario.objects.filter(username="nuevo").exists())

    def test_logout_cierra_la_sesion(self):
        usuario = Estudiante.objects.create_user(username="est", password="secreta123")
        self.client.force_login(usuario)
        self.client.post(reverse("usuarios:logout"))
        self.assertEqual(self.client.get(reverse("panel_estudiante")).status_code, 302)


class GuardaRolTest(TestCase):
    def test_rol_requerido_bloquea_a_otro_rol(self):
        vista = rol_requerido("administrador")(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/")
        request.user = Docente.objects.create_user(username="doc")
        request.session = SessionStore()
        request._messages = FallbackStorage(request)
        self.assertEqual(vista(request).status_code, 302)

    def test_rol_requerido_deja_pasar_al_rol_correcto(self):
        vista = rol_requerido("administrador")(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/")
        request.user = Administrador.objects.create_user(username="admin")
        self.assertEqual(vista(request).content, b"ok")

    def test_panel_rechaza_usuario_sin_perfil(self):
        # Review Focus 1: un superusuario es Usuario puro, sin perfil especializado.
        self.client.force_login(Usuario.objects.create_superuser(
            username="root", password="x", email="root@uleam.edu.ec"))
        respuesta = self.client.get(reverse("panel_docente"))
        self.assertEqual(respuesta.status_code, 302)


class DisponibilidadTest(TestCase):
    def setUp(self):
        self.docente = Docente.objects.create_user(username="doc", password="secreta123")
        self.client.force_login(self.docente)

    def test_declarar_franja_la_crea_y_notifica(self):
        respuesta = self.client.post(reverse("usuarios:disponibilidad"),
            {"dia": 1, "hora_inicio": "07:00", "hora_fin": "10:00"})
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(self.docente.disponibilidades.count(), 1)
        self.assertTrue(Notificacion.objects.filter(tipo="disponibilidad").exists())

    def test_franja_solapada_no_se_crea(self):
        self.docente.agregar_disponibilidad(1, time(7), time(10))
        respuesta = self.client.post(reverse("usuarios:disponibilidad"),
            {"dia": 1, "hora_inicio": "09:00", "hora_fin": "11:00"}, follow=True)
        self.assertEqual(self.docente.disponibilidades.count(), 1)
        self.assertContains(respuesta, "solapa")

    def test_eliminar_franja(self):
        franja = self.docente.agregar_disponibilidad(2, time(8), time(10))
        self.client.post(reverse("usuarios:eliminar_disponibilidad", args=[franja.pk]))
        self.assertFalse(self.docente.disponibilidades.exists())

    def test_estudiante_no_puede_declarar(self):
        self.client.force_login(Estudiante.objects.create_user(username="est"))
        self.assertEqual(self.client.get(reverse("usuarios:disponibilidad")).status_code, 302)
