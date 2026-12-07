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


class PerfilTest(TestCase):
    def setUp(self):
        self.estudiante = Estudiante.objects.create_user(
            username="ana", password="vieja12345", estado=Usuario.Estado.ACTIVA)
        self.client.force_login(self.estudiante)

    def test_inicio_de_usuarios_redirige_segun_la_sesion(self):
        self.assertRedirects(self.client.get(reverse("usuarios:inicio")),
                             reverse("panel_estudiante"), fetch_redirect_response=False)
        self.client.logout()
        self.assertRedirects(self.client.get(reverse("usuarios:inicio")),
                             reverse("usuarios:login"), fetch_redirect_response=False)

    def test_perfil_muestra_datos_y_permisos(self):
        respuesta = self.client.get(reverse("usuarios:perfil"))
        self.assertContains(respuesta, "ana")
        self.assertContains(respuesta, "ver_horario")

    def test_perfil_exige_sesion(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("usuarios:perfil")).status_code, 302)

    def test_editar_perfil(self):
        self.client.post(reverse("usuarios:editar_perfil"),
                         {"first_name": "Ana", "last_name": "Mera", "email": "ana@uleam.edu.ec"})
        self.estudiante.refresh_from_db()
        self.assertEqual(self.estudiante.get_full_name(), "Ana Mera")

    def test_editar_perfil_no_acepta_correo_de_otro(self):
        Estudiante.objects.create_user(username="luis", email="luis@uleam.edu.ec")
        respuesta = self.client.post(reverse("usuarios:editar_perfil"),
                                     {"first_name": "", "last_name": "", "email": "LUIS@uleam.edu.ec"})
        self.assertContains(respuesta, "ya lo usa otra cuenta")

    def test_cambiar_password_mantiene_la_sesion(self):
        self.client.post(reverse("usuarios:cambiar_password"), {
            "old_password": "vieja12345",
            "new_password1": "NuevaClave#2026", "new_password2": "NuevaClave#2026"})
        self.estudiante.refresh_from_db()
        self.assertTrue(self.estudiante.check_password("NuevaClave#2026"))
        self.assertEqual(self.client.get(reverse("usuarios:perfil")).status_code, 200)

    def test_registro_rechaza_usuario_y_correo_repetidos(self):
        self.client.logout()
        Estudiante.objects.create_user(username="Pedro", email="pedro@uleam.edu.ec")
        respuesta = self.client.post(reverse("usuarios:registro"), {
            "username": "pedro", "email": "PEDRO@uleam.edu.ec", "semestre": 1,
            "password1": "Clave#2026x", "password2": "Clave#2026x"})
        self.assertContains(respuesta, "Ese nombre de usuario ya existe")
        self.assertContains(respuesta, "Ese correo ya está registrado")

    def test_registro_publico_no_permite_crear_administradores(self):
        self.client.logout()
        self.client.post(reverse("usuarios:registro"), {
            "rol": "administrador", "username": "intruso", "semestre": 1,
            "password1": "Clave#2026x", "password2": "Clave#2026x"})
        self.assertEqual(Usuario.objects.get(username="intruso").rol, Usuario.Rol.ESTUDIANTE)
