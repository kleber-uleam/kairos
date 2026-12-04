from django.test import TestCase
from django.urls import reverse

from apps.usuarios.models import Usuario

from .eventos import publicar
from .models import Notificacion
from .patrones.observer import Evento
from .selectors import bandeja


class ObserverTest(TestCase):
    def setUp(self):
        self.ana = Usuario.objects.create_user(username="ana")
        self.luis = Usuario.objects.create_user(username="luis")

    def test_publicar_crea_una_notificacion_por_destinatario(self):
        total = publicar(Evento(tipo="horario", titulo="Horario publicado",
                                destinatarios=(self.ana, self.luis)))
        self.assertEqual(total, 2)
        self.assertEqual(Notificacion.objects.filter(leida=False).count(), 2)

    def test_destinatarios_duplicados_se_colapsan(self):
        publicar(Evento(tipo="conflicto", titulo="Cruce",
                        destinatarios=(self.ana, self.ana)))
        self.assertEqual(Notificacion.objects.filter(destinatario=self.ana).count(), 1)

    def test_evento_sin_destinatarios_no_crea_nada(self):
        self.assertEqual(publicar(Evento(tipo="horario", titulo="x")), 0)

    def test_marcar_leida(self):
        publicar(Evento(tipo="horario", titulo="x", destinatarios=(self.ana,)))
        n = Notificacion.objects.get()
        n.marcar_leida()
        self.assertTrue(Notificacion.objects.get(pk=n.pk).leida)

    def test_bandeja_solo_del_usuario(self):
        publicar(Evento(tipo="horario", titulo="a", destinatarios=(self.ana,)))
        publicar(Evento(tipo="horario", titulo="b", destinatarios=(self.luis,)))
        self.assertEqual([n.titulo for n in bandeja(self.ana)], ["a"])


class BandejaVistaTest(TestCase):
    def test_requiere_login(self):
        self.assertEqual(self.client.get(reverse("notificaciones:bandeja")).status_code, 302)

    def test_muestra_las_del_usuario(self):
        usuario = Usuario.objects.create_user(username="ana", password="x")
        publicar(Evento(tipo="horario", titulo="Publicado", destinatarios=(usuario,)))
        self.client.force_login(usuario)
        respuesta = self.client.get(reverse("notificaciones:bandeja"))
        self.assertContains(respuesta, "Publicado")
