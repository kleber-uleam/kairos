from dataclasses import replace
from datetime import time
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from apps.horarios.models import Horario, SesionClase
from apps.horarios.patrones.mediador_sesion import MediadorSesion
from apps.horarios.services import DatosSesion, agregar_sesion, crear_horario
from apps.usuarios.models import Administrador, Docente, Estudiante

from .models import Conflicto
from .patrones.clasificacion import PrioridadPorTipo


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


class ClasificacionTest(TestCase):
    def test_prioridad_por_tipo(self):
        casos = [("docente", "alta"), ("grupo", "alta"), ("aula", "media")]
        for tipo, esperada in casos:
            with self.subTest(tipo=tipo):
                self.assertEqual(PrioridadPorTipo().prioridad(Conflicto(tipo=tipo)), esperada)

    def test_ordenar_pone_primero_las_altas(self):
        alta, media = Conflicto(tipo="docente"), Conflicto(tipo="aula")
        self.assertEqual(PrioridadPorTipo().ordenar([media, alta])[0].tipo, "docente")


class ConsolaTest(TestCase):
    def setUp(self):
        self.admin = Administrador.objects.create_user(username="admin",
                                                       password="secreta123")
        self.client.force_login(self.admin)
        self.horario = Horario.objects.create(periodo="2026-2", nombre="Horario 2026-2")
        docente_1 = Docente.objects.create_user(username="d1")
        docente_2 = Docente.objects.create_user(username="d2")
        self.sesion_1 = SesionClase.objects.create(
            horario=self.horario, materia="Redes", profesor=docente_1, grupo="6A",
            aula="A-101", dia=1, hora_inicio=time(7), hora_fin=time(9))
        self.sesion_2 = SesionClase.objects.create(
            horario=self.horario, materia="Redes", profesor=docente_2, grupo="6B",
            aula="A-101", dia=1, hora_inicio=time(8), hora_fin=time(10))
        self.conflicto_aula = Conflicto.objects.create(
            sesion_1=self.sesion_1, sesion_2=self.sesion_2, tipo="aula",
            descripcion="Cruce de aula")
        tercera = SesionClase.objects.create(
            horario=self.horario, materia="Redes", profesor=docente_1, grupo="7A",
            aula="A-102", dia=2, hora_inicio=time(7), hora_fin=time(9))
        cuarta = SesionClase.objects.create(
            horario=self.horario, materia="Redes", profesor=docente_1, grupo="7B",
            aula="A-103", dia=2, hora_inicio=time(8), hora_fin=time(10))
        Conflicto.objects.create(sesion_1=tercera, sesion_2=cuarta, tipo="docente",
                                 descripcion="Cruce de docente")

    def test_lista_muestra_conflictos_pendientes(self):
        respuesta = self.client.get(reverse("conflictos:lista"))
        self.assertContains(respuesta, "Pendiente")

    def test_lista_filtra_por_tipo(self):
        respuesta = self.client.get(reverse("conflictos:lista"), {"tipo": "aula"})
        self.assertNotContains(respuesta, "Cruce de docente")

    def test_estudiante_no_entra(self):
        self.client.force_login(Estudiante.objects.create_user(username="est"))
        self.assertEqual(self.client.get(reverse("conflictos:lista")).status_code, 302)

    def test_resolver_sin_corregir_muestra_el_motivo(self):
        respuesta = self.client.post(
            reverse("conflictos:resolver", args=[self.conflicto_aula.pk]), follow=True)
        self.assertContains(respuesta, "El conflicto todavía existe")

    def test_resolver_tras_mover_la_sesion(self):
        conf = Conflicto.objects.filter(tipo="aula").first()
        MediadorSesion().mover(conf.sesion_2, aula="OTRA")
        self.client.post(reverse("conflictos:resolver", args=[conf.pk]))
        self.assertEqual(Conflicto.objects.get(pk=conf.pk).estado, "resuelto")

    def test_revisar_registra_conflictos(self):
        self.client.post(reverse("conflictos:revisar", args=[self.horario.pk]))
        self.assertTrue(Conflicto.objects.exists())
