import re
from datetime import time

from django.contrib.messages.storage.fallback import FallbackStorage
from django.core import mail
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse

from apps.notificaciones.models import Notificacion

from .context_processors import seccion_de
from .decoradores import rol_requerido
from .models import Administrador, Docente, Estudiante, Usuario
from .services.estados import estado_de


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

    def test_login_acepta_el_correo_como_identificador(self):
        Administrador.objects.create_user(
            username="correo", password="secreta123",
            email="admin@uleam.edu.ec", estado=Usuario.Estado.ACTIVA)
        respuesta = self.client.post(reverse("usuarios:login"),
            {"identificador": "ADMIN@uleam.edu.ec", "password": "secreta123"})
        self.assertRedirects(respuesta, reverse("panel_administrador"))

    def test_login_no_pide_metodo_de_acceso(self):
        respuesta = self.client.get(reverse("usuarios:login"))
        self.assertNotContains(respuesta, "Método de acceso")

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
                         {"first_name": "Ana", "last_name": "Mera", "email": "ana@uleam.edu.ec",
                          "semestre": 1})
        self.estudiante.refresh_from_db()
        self.assertEqual(self.estudiante.get_full_name(), "Ana Mera")

    def test_editar_perfil_no_acepta_correo_de_otro(self):
        Estudiante.objects.create_user(username="luis", email="luis@uleam.edu.ec")
        respuesta = self.client.post(reverse("usuarios:editar_perfil"),
                                     {"first_name": "", "last_name": "", "email": "LUIS@uleam.edu.ec",
                                      "semestre": 1})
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


class GestionUsuariosTest(TestCase):
    def setUp(self):
        self.admin = Administrador.objects.create_user(
            username="admin", password="x", estado=Usuario.Estado.ACTIVA)
        self.estudiante = Estudiante.objects.create_user(username="maria", first_name="María")
        self.client.force_login(self.admin)

    def test_lista_filtra_por_rol_y_busca(self):
        Docente.objects.create_user(username="profe")
        respuesta = self.client.get(reverse("usuarios:lista"), {"rol": "estudiante"})
        self.assertContains(respuesta, "maria")
        self.assertNotContains(respuesta, "profe")
        self.assertContains(self.client.get(reverse("usuarios:lista"), {"q": "marí"}), "maria")

    def test_lista_solo_para_administradores(self):
        self.client.force_login(self.estudiante)
        self.assertEqual(self.client.get(reverse("usuarios:lista")).status_code, 302)

    def test_activar_y_suspender_cuenta(self):
        url = reverse("usuarios:cambiar_estado", args=[self.estudiante.pk])
        self.client.post(url, {"estado": Usuario.Estado.ACTIVA})
        self.estudiante.refresh_from_db()
        self.assertEqual(self.estudiante.estado, Usuario.Estado.ACTIVA)
        self.client.post(url, {"estado": Usuario.Estado.SUSPENDIDA})
        self.estudiante.refresh_from_db()
        self.assertEqual(self.estudiante.estado, Usuario.Estado.SUSPENDIDA)

    def test_transicion_no_permitida_no_cambia_el_estado(self):
        url = reverse("usuarios:cambiar_estado", args=[self.estudiante.pk])
        self.client.post(url, {"estado": Usuario.Estado.SUSPENDIDA})  # pendiente -> suspendida
        self.estudiante.refresh_from_db()
        self.assertEqual(self.estudiante.estado, Usuario.Estado.PENDIENTE)

    def test_no_puede_cambiar_su_propia_cuenta(self):
        self.client.post(reverse("usuarios:cambiar_estado", args=[self.admin.pk]),
                         {"estado": Usuario.Estado.BLOQUEADA})
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.estado, Usuario.Estado.ACTIVA)

    def test_volver_no_redirige_a_otro_sitio(self):
        respuesta = self.client.post(
            reverse("usuarios:cambiar_estado", args=[self.estudiante.pk]),
            {"estado": Usuario.Estado.ACTIVA, "volver": "https://otro-sitio.com/"})
        self.assertEqual(respuesta.url, reverse("usuarios:lista"))

    def test_cuenta_suspendida_no_inicia_sesion(self):
        self.estudiante.set_password("secreta123")
        self.estudiante.estado = Usuario.Estado.SUSPENDIDA
        self.estudiante.save()
        self.client.logout()
        respuesta = self.client.post(reverse("usuarios:login"),
            {"identificador": "maria", "password": "secreta123", "metodo": "password"})
        self.assertContains(respuesta, "Tu cuenta está suspendida")

    def test_crear_cuenta_de_docente_activa(self):
        self.client.post(reverse("usuarios:crear"), {
            "rol": "docente", "username": "luis", "first_name": "Luis",
            "password1": "Clave#2026x", "password2": "Clave#2026x"})
        docente = Docente.objects.get(username="luis")
        self.assertEqual(docente.estado, Usuario.Estado.ACTIVA)
        self.client.logout()
        respuesta = self.client.post(reverse("usuarios:login"),
            {"identificador": "luis", "password": "Clave#2026x", "metodo": "password"})
        self.assertRedirects(respuesta, reverse("panel_docente"), fetch_redirect_response=False)

    def test_menu_muestra_usuarios_solo_al_administrador(self):
        self.assertContains(self.client.get(reverse("panel_administrador")),
                            reverse("usuarios:lista"))
        docente = Docente.objects.create_user(username="d", estado=Usuario.Estado.ACTIVA)
        self.client.force_login(docente)
        self.assertNotContains(self.client.get(reverse("panel_docente")),
                               reverse("usuarios:lista"))


class DisponibilidadAvanzadaTest(TestCase):
    def setUp(self):
        self.docente = Docente.objects.create_user(
            username="doc", password="x", estado=Usuario.Estado.ACTIVA)
        self.client.force_login(self.docente)

    def test_franja_fuera_de_jornada_no_se_crea(self):
        self.client.post(reverse("usuarios:disponibilidad"),
                         {"dia": 1, "hora_inicio": "06:00", "hora_fin": "08:00"})
        self.client.post(reverse("usuarios:disponibilidad"),
                         {"dia": 1, "hora_inicio": "20:00", "hora_fin": "22:00"})
        self.assertFalse(self.docente.disponibilidades.exists())

    def test_editar_franja(self):
        franja = self.docente.agregar_disponibilidad(1, time(8), time(10))
        self.client.post(reverse("usuarios:editar_disponibilidad", args=[franja.pk]),
                         {"dia": 2, "hora_inicio": "09:00", "hora_fin": "11:00",
                          "modalidad": "virtual"})
        nueva = self.docente.disponibilidades.get()
        self.assertEqual((nueva.dia, nueva.hora_inicio, nueva.modalidad),
                         (2, time(9), "virtual"))

    def test_editar_con_solape_conserva_la_original(self):
        franja = self.docente.agregar_disponibilidad(1, time(8), time(10))
        self.docente.agregar_disponibilidad(1, time(12), time(14))
        self.client.post(reverse("usuarios:editar_disponibilidad", args=[franja.pk]),
                         {"dia": 1, "hora_inicio": "13:00", "hora_fin": "15:00",
                          "modalidad": "presencial"})
        self.assertTrue(self.docente.disponibilidades.filter(pk=franja.pk).exists())

    def test_no_puede_editar_franja_de_otro_docente(self):
        otro = Docente.objects.create_user(username="otro")
        franja = otro.agregar_disponibilidad(1, time(8), time(10))
        respuesta = self.client.get(reverse("usuarios:editar_disponibilidad", args=[franja.pk]))
        self.assertEqual(respuesta.status_code, 404)

    def test_resumen_de_horas(self):
        self.docente.agregar_disponibilidad(1, time(8), time(10))
        self.docente.agregar_disponibilidad(1, time(14), time(15, 30))
        self.docente.agregar_disponibilidad(3, time(7), time(9))
        self.assertEqual(self.docente.horas_disponibles(),
                         (5.5, [("Lunes", 3.5), ("Miércoles", 2.0)]))

    def test_cambiar_estado_de_disponibilidad(self):
        url = reverse("usuarios:estado_disponibilidad")
        self.client.post(url, {"estado": Docente.Disponibilidad.LICENCIA})
        self.docente.refresh_from_db()
        self.assertEqual(self.docente.estado_disponibilidad, Docente.Disponibilidad.LICENCIA)
        # Desde licencia solo se puede volver a disponible (State)
        self.client.post(url, {"estado": Docente.Disponibilidad.NO_DISPONIBLE})
        self.docente.refresh_from_db()
        self.assertEqual(self.docente.estado_disponibilidad, Docente.Disponibilidad.LICENCIA)


class SeguridadCuentaTest(TestCase):
    def setUp(self):
        self.estudiante = Estudiante.objects.create_user(
            username="bea", password="buena123", email="bea@uleam.edu.ec",
            estado=Usuario.Estado.ACTIVA)

    def _login(self, password):
        return self.client.post(reverse("usuarios:login"),
            {"identificador": "bea", "password": password, "metodo": "password"})

    def test_bloquea_tras_cinco_intentos_fallidos(self):
        for _ in range(5):
            self._login("mal")
        self.estudiante.refresh_from_db()
        self.assertEqual(self.estudiante.estado, Usuario.Estado.BLOQUEADA)
        self.assertContains(self._login("buena123"), "Tu cuenta está bloqueada")
        self.assertIn("intentos fallidos", self.estudiante.cambios_estado.first().motivo)

    def test_login_correcto_reinicia_el_contador(self):
        for _ in range(4):
            self._login("mal")
        self._login("buena123")
        self.estudiante.refresh_from_db()
        self.assertEqual(self.estudiante.intentos_fallidos, 0)

    def test_reactivar_reinicia_el_contador(self):
        for _ in range(5):
            self._login("mal")
        self.estudiante.refresh_from_db()
        estado_de(self.estudiante).cambiar_a(self.estudiante, Usuario.Estado.ACTIVA)
        self.assertEqual(self.estudiante.intentos_fallidos, 0)

    def test_recuperar_contrasena_por_correo(self):
        respuesta = self.client.post(reverse("usuarios:recuperar"), {"email": "bea@uleam.edu.ec"})
        self.assertRedirects(respuesta, reverse("usuarios:recuperar_enviado"))
        self.assertEqual(len(mail.outbox), 1)
        enlace = re.search(r"http://testserver(\S+)", mail.outbox[0].body).group(1)
        respuesta = self.client.get(enlace, follow=True)
        url_formulario = respuesta.redirect_chain[-1][0]
        self.client.post(url_formulario, {"new_password1": "NuevaClave#2026",
                                          "new_password2": "NuevaClave#2026"})
        self.estudiante.refresh_from_db()
        self.assertTrue(self.estudiante.check_password("NuevaClave#2026"))

    def test_recuperar_con_correo_desconocido_no_envia_nada(self):
        self.client.post(reverse("usuarios:recuperar"), {"email": "nadie@uleam.edu.ec"})
        self.assertEqual(len(mail.outbox), 0)

    def test_editar_datos_del_rol(self):
        self.client.force_login(self.estudiante)
        self.client.post(reverse("usuarios:editar_perfil"), {
            "first_name": "", "last_name": "", "email": "bea@uleam.edu.ec",
            "carrera": "Software", "semestre": 4})
        self.estudiante.refresh_from_db()
        self.assertEqual((self.estudiante.carrera, self.estudiante.semestre), ("Software", 4))


class AdministracionAvanzadaTest(TestCase):
    def setUp(self):
        self.admin = Administrador.objects.create_user(
            username="admin", password="x", estado=Usuario.Estado.ACTIVA)
        self.client.force_login(self.admin)

    def test_detalle_muestra_datos_e_historial(self):
        estudiante = Estudiante.objects.create_user(username="ana", carrera="Software")
        self.client.post(reverse("usuarios:cambiar_estado", args=[estudiante.pk]),
                         {"estado": Usuario.Estado.ACTIVA, "motivo": "Validó su matrícula"})
        respuesta = self.client.get(reverse("usuarios:detalle", args=[estudiante.pk]))
        self.assertContains(respuesta, "Software")
        self.assertContains(respuesta, "Validó su matrícula")
        cambio = estudiante.cambios_estado.get()
        self.assertEqual(cambio.realizado_por_id, self.admin.pk)

    def test_detalle_de_docente_muestra_su_disponibilidad(self):
        docente = Docente.objects.create_user(username="profe")
        docente.agregar_disponibilidad(2, time(8), time(11))
        respuesta = self.client.get(reverse("usuarios:detalle", args=[docente.pk]))
        self.assertContains(respuesta, "Martes")
        self.assertContains(respuesta, "3,0 h")

    def test_restablecer_contrasena_de_otro_usuario(self):
        estudiante = Estudiante.objects.create_user(username="ana", password="vieja")
        self.client.post(reverse("usuarios:restablecer_password", args=[estudiante.pk]),
                         {"new_password1": "NuevaClave#2026", "new_password2": "NuevaClave#2026"})
        estudiante.refresh_from_db()
        self.assertTrue(estudiante.check_password("NuevaClave#2026"))

    def test_no_restablece_su_propia_contrasena_desde_ahi(self):
        respuesta = self.client.get(reverse("usuarios:restablecer_password", args=[self.admin.pk]))
        self.assertRedirects(respuesta, reverse("usuarios:cambiar_password"))

    def test_paginacion_conserva_los_filtros(self):
        for i in range(25):
            Estudiante.objects.create_user(username=f"est{i:02d}")
        respuesta = self.client.get(reverse("usuarios:lista"), {"rol": "estudiante"})
        self.assertContains(respuesta, "Página 1 de 2")
        self.assertContains(respuesta, "rol=estudiante&pagina=2")

    def test_exportar_csv_con_filtros(self):
        Estudiante.objects.create_user(username="maría", first_name="María")
        Docente.objects.create_user(username="profe")
        respuesta = self.client.get(reverse("usuarios:exportar"), {"rol": "estudiante"})
        texto = respuesta.content.decode("utf-8-sig")
        self.assertIn("maría,María", texto)
        self.assertNotIn("profe", texto)
        self.assertIn("attachment", respuesta["Content-Disposition"])

    def test_exportar_solo_para_administradores(self):
        self.client.force_login(Docente.objects.create_user(username="d"))
        self.assertEqual(self.client.get(reverse("usuarios:exportar")).status_code, 302)


class SeccionMenuTest(TestCase):
    """El menú lateral marca la sección de la ruta abierta, subsecciones incluidas."""

    def test_la_seccion_sale_de_la_ruta(self):
        casos = {
            "/": "inicio",
            "/horarios/": "horarios",
            "/horarios/7/rejilla/": "horarios",
            "/recursos/materias/": "recursos",
            "/recursos/grupos/3/": "inscripcion",
            "/conflictos/": "conflictos",
            "/usuarios/lista/": "usuarios",
            "/usuarios/5/": "usuarios",
            "/usuarios/disponibilidad/": "disponibilidad",
            "/usuarios/perfil/": "",
            "/panel/administrador/": "",
        }
        for ruta, esperado in casos.items():
            with self.subTest(ruta=ruta):
                self.assertEqual(seccion_de(ruta), esperado)

    def test_la_consola_no_marca_una_seccion_ajena(self):
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        respuesta = self.client.get(reverse("panel_administrador"))
        self.assertNotContains(respuesta, 'aria-current="page"')
