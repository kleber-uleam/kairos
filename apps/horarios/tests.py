from datetime import time

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from . import services
from .builders import HorarioBuilder
from .facade import horarios
from .fabricas import obtener_fabrica
from .models import Horario
from .observadores import ContadorEventos, eventos_horario
from .proxy import ProxyConsultasCache
from .services import DatosSesion


class BaseTest(TestCase):
    def setUp(self):
        self.profe = get_user_model().objects.create_user(
            username="profe_test", password="x12345678"
        )

    def datos(self, aula="101", dia=1, inicio=(8, 0), fin=(10, 0)):
        return DatosSesion(
            materia="Mate", profesor=self.profe, grupo="A1", aula=aula,
            dia=dia, hora_inicio=time(*inicio), hora_fin=time(*fin),
        )


class ReglasTest(BaseTest):
    def test_horas_invertidas_se_rechazan(self):
        h = services.crear_horario(periodo="2027-1", nombre="H")
        with self.assertRaises(ValidationError):
            services.agregar_sesion(h, self.datos(inicio=(12, 0), fin=(10, 0)))

    def test_virtual_exige_enlace(self):
        h = services.crear_horario(
            periodo="2027-1", nombre="V", modalidad="virtual"
        )
        with self.assertRaises(ValidationError):
            services.agregar_sesion(h, self.datos(aula="101"))
        sesion = services.agregar_sesion(
            h, self.datos(aula="https://meet.example.com/x")
        )
        self.assertEqual(sesion.horario, h)

    def test_presencial_exige_aula(self):
        h = services.crear_horario(periodo="2027-1", nombre="P")
        with self.assertRaises(ValidationError):
            services.agregar_sesion(h, self.datos(aula="  "))

    def test_horario_publicado_no_se_modifica(self):
        h = services.crear_horario(periodo="2027-1", nombre="P")
        services.agregar_sesion(h, self.datos())
        services.publicar_horario(h)
        with self.assertRaises(ValidationError):
            services.agregar_sesion(h, self.datos(dia=2))


class FabricaTest(TestCase):
    def test_fabrica_valida(self):
        self.assertEqual(len(obtener_fabrica("virtual").crear_reglas()), 4)

    def test_modalidad_invalida(self):
        with self.assertRaises(ValidationError):
            obtener_fabrica("hibrida")


class BuilderTest(BaseTest):
    def test_construye_horario_con_sesiones(self):
        h = (
            HorarioBuilder().con_periodo("2027-1").con_nombre("B")
            .agregar_sesion(
                materia="X", profesor=self.profe, grupo="A1", aula="101",
                dia=1, hora_inicio=time(8, 0), hora_fin=time(10, 0),
            )
            .publicado().construir()
        )
        self.assertEqual(h.sesiones.count(), 1)
        self.assertEqual(h.estado, Horario.Estado.PUBLICADO)

    def test_no_guarda_nada_si_una_sesion_falla(self):
        builder = (
            HorarioBuilder().con_periodo("2027-1").con_nombre("Falla")
            .agregar_sesion(
                materia="X", profesor=self.profe, grupo="A1", aula="101",
                dia=1, hora_inicio=time(12, 0), hora_fin=time(10, 0),
            )
        )
        with self.assertRaises(ValidationError):
            builder.construir()
        self.assertFalse(Horario.objects.filter(nombre="Falla").exists())


class ClonarTest(BaseTest):
    def test_clona_como_borrador_con_sesiones(self):
        h = services.crear_horario(periodo="2027-1", nombre="Original")
        services.agregar_sesion(h, self.datos())
        services.publicar_horario(h)
        copia = services.clonar_horario(h, periodo="2027-2", nombre="Copia")
        self.assertEqual(copia.estado, Horario.Estado.BORRADOR)
        self.assertEqual(copia.sesiones.count(), 1)
        self.assertEqual(h.sesiones.count(), 1)


class MediadorObserverTest(BaseTest):
    def test_cruce_de_profesor_se_rechaza_al_agregar(self):
        h = services.crear_horario(periodo="2027-1", nombre="Cruce")
        services.agregar_sesion(h, self.datos(inicio=(8, 0), fin=(10, 0)))
        with self.assertRaises(ValidationError):
            services.agregar_sesion(h, self.datos(inicio=(9, 0), fin=(11, 0)))
        self.assertEqual(h.sesiones.count(), 1)
        horarios.publicar(h)  # el mediador publica el horario sin cruces
        h.refresh_from_db()
        self.assertEqual(h.estado, Horario.Estado.PUBLICADO)

    def test_publicar_notifica_al_observador(self):
        contador = ContadorEventos()
        eventos_horario.suscribir(contador)
        self.addCleanup(eventos_horario.desuscribir, contador)
        h = services.crear_horario(periodo="2027-1", nombre="Obs")
        services.agregar_sesion(h, self.datos())
        horarios.publicar(h)
        self.assertEqual(contador.conteo, {"horario_publicado": 1})


class ProxyTest(BaseTest):
    def test_cache_evita_consultas_repetidas_y_se_limpia(self):
        proxy = ProxyConsultasCache()
        h = services.crear_horario(periodo="2027-1", nombre="Cache")
        services.agregar_sesion(h, self.datos())
        services.publicar_horario(h)

        self.assertEqual(len(proxy.por_grupo("A1")), 1)
        self.assertEqual(len(proxy.por_grupo("A1")), 1)
        self.assertEqual(proxy.consultas_reales, 1)  # la 2.ª salió del cache

        proxy.actualizar("horario_publicado", h)  # invalida el cache
        proxy.por_grupo("A1")
        self.assertEqual(proxy.consultas_reales, 2)


class ReporteTest(BaseTest):
    def test_combina_reporte_y_formato(self):
        h = services.crear_horario(periodo="2027-1", nombre="Rep")
        services.agregar_sesion(h, self.datos())
        texto = horarios.reporte(h, "resumen", "texto")
        self.assertIn("Total | 2.0", texto)
        csv_detalle = horarios.reporte(h, "detalle", "csv")
        self.assertIn("Mate", csv_detalle)
        with self.assertRaises(ValueError):
            horarios.reporte(h, "otro", "texto")