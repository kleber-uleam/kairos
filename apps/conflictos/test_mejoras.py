from dataclasses import replace
from datetime import time
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.horarios.models import Horario, SesionClase
from apps.horarios.services import DatosSesion
from apps.usuarios.models import Administrador, Docente, Estudiante
from .models import Conflicto
from .estrategias import ConflictoDocente, EstrategiaConflicto
from .services import ConflictosFacade, DetectorConflictos, conflictos


class MejorasConflictosTest(TestCase):
    def setUp(self):
        self.profesor = Docente.objects.create_user(username='docente_mejoras')
        self.otro_profesor = Docente.objects.create_user(username='otro_mejoras')
        self.horario = Horario.objects.create(periodo='2026-2', nombre='Software')
        self.datos = DatosSesion('Programación', self.profesor, 'A', '101', 1,
                                 time(8), time(10))
        self.sesion = self.crear_sesion()

    def crear_sesion(self, **cambios):
        datos = dict(horario=self.horario, materia='Programación',
                     profesor=self.profesor, grupo='A', aula='101', dia=1,
                     hora_inicio=time(8), hora_fin=time(10))
        datos.update(cambios)
        return SesionClase.objects.create(**datos)

    def test_cruce_total_y_contenido(self):
        for inicio, fin in [(time(8), time(10)), (time(8, 30), time(9)),
                            (time(7), time(11))]:
            with self.subTest(inicio=inicio, fin=fin):
                datos = replace(self.datos, hora_inicio=inicio, hora_fin=fin)
                self.assertEqual(len(DetectorConflictos().detectar(self.horario, datos)), 3)

    def test_excluir_sesion_propia(self):
        self.assertEqual(DetectorConflictos().detectar(
            self.horario, self.sesion, excluir=self.sesion.pk), [])

    def test_normaliza_grupo_y_aula(self):
        datos = replace(self.datos, grupo=' a ', aula=' 101 ')
        tipos = {h.tipo for h in DetectorConflictos().detectar(self.horario, datos)}
        self.assertEqual(tipos, set(Conflicto.Tipo.values))

    def test_virtual_no_choca_por_aula_fisica(self):
        self.horario.estado = Horario.Estado.PUBLICADO
        self.horario.save(update_fields=['estado'])
        virtual = Horario.objects.create(periodo=self.horario.periodo,
            nombre='Virtual', modalidad=Horario.Modalidad.VIRTUAL)
        tipos = {h.tipo for h in DetectorConflictos().detectar(virtual, self.datos)}
        self.assertEqual(tipos, {Conflicto.Tipo.DOCENTE, Conflicto.Tipo.GRUPO})

    def test_sesiones_existentes_invalidas_no_generan_cruces(self):
        for inicio, fin in [(time(9), time(9)), (time(9, 30), time(8, 30))]:
            self.crear_sesion(hora_inicio=inicio, hora_fin=fin)
        hallazgos = DetectorConflictos().detectar(self.horario, self.datos)
        self.assertEqual(len(hallazgos), 3)
        self.assertEqual({h.sesion.pk for h in hallazgos}, {self.sesion.pk})

    def test_grupos_vacios_no_son_un_grupo_compartido(self):
        self.sesion.grupo = ' '
        self.sesion.save(update_fields=['grupo'])
        datos = replace(self.datos, grupo='', profesor=self.otro_profesor, aula='102')
        self.assertEqual(DetectorConflictos().detectar(self.horario, datos), [])

    def test_estrategia_debe_declarar_tipo(self):
        class Incompleta(EstrategiaConflicto):
            def detectar(self, horario, datos, sesion):
                return None
        with self.assertRaises(TypeError):
            Incompleta()
        self.assertEqual(ConflictoDocente().tipo, Conflicto.Tipo.DOCENTE)

    def test_estrategias_iterables_se_pueden_reutilizar(self):
        detector = DetectorConflictos(estrategias=(e for e in [ConflictoDocente()]))
        for _ in range(2):
            hallazgos = detector.detectar(self.horario, self.datos)
            self.assertEqual(len(hallazgos), 1)
            self.assertEqual(hallazgos[0].tipo, Conflicto.Tipo.DOCENTE)

    def test_no_resuelve_sin_estrategia_del_tipo(self):
        segunda = self.crear_sesion()
        conflicto = Conflicto.objects.create(sesion_1=self.sesion, sesion_2=segunda,
            tipo=Conflicto.Tipo.AULA, descripcion='Aula ocupada')
        fachada = ConflictosFacade(detector=DetectorConflictos(estrategias=[ConflictoDocente()]))
        with self.assertRaisesMessage(ValidationError, 'No hay una estrategia'):
            fachada.resolver(conflicto)
        conflicto.refresh_from_db()
        self.assertEqual(conflicto.estado, Conflicto.Estado.PENDIENTE)
        self.assertIsNone(conflicto.fecha_resolucion)

    def test_actualiza_descripcion_y_reabre_sin_duplicar(self):
        segunda = self.crear_sesion(materia='Redes', hora_inicio=time(9), hora_fin=time(11))
        conflictos.revisar(self.horario)
        conflicto = Conflicto.objects.get(tipo=Conflicto.Tipo.AULA)
        self.assertIn('Redes', conflicto.descripcion)
        segunda.aula = '102'
        segunda.save(update_fields=['aula'])
        conflictos.resolver(conflicto)
        segunda.aula = '101'
        segunda.materia = 'Bases de datos'
        segunda.hora_inicio = time(9, 15)
        segunda.save(update_fields=['aula', 'materia', 'hora_inicio'])
        conflictos.revisar(self.horario)
        conflicto.refresh_from_db()
        self.assertEqual(conflicto.estado, Conflicto.Estado.PENDIENTE)
        self.assertIsNone(conflicto.fecha_resolucion)
        self.assertIn('Bases de datos', conflicto.descripcion)
        self.assertIn('09:15', conflicto.descripcion)
        self.assertEqual(Conflicto.objects.count(), 3)
        descripcion = conflicto.descripcion
        conflictos.revisar(self.horario)
        conflicto.refresh_from_db()
        self.assertEqual(conflicto.descripcion, descripcion)

    def test_alternativas_solo_para_conflictos_de_aula_pendientes(self):
        segunda = self.crear_sesion()
        conflictos.revisar(self.horario)
        admin = Administrador.objects.create_user(username='admin_mejoras')
        self.client.force_login(admin)
        with patch('apps.conflictos.views.MediadorSesion.alternativas', return_value=[]) as alternativas:
            respuesta = self.client.get(reverse('conflictos:lista'))
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(alternativas.call_count, 1)
            self.assertEqual(alternativas.call_args.args[0].pk, segunda.pk)
            Conflicto.objects.update(estado=Conflicto.Estado.RESUELTO)
            alternativas.reset_mock()
            respuesta = self.client.get(reverse('conflictos:lista'), {'estado': 'resuelto'})
            self.assertEqual(respuesta.status_code, 200)
            alternativas.assert_not_called()

    def test_operaciones_de_escritura_requieren_post_y_rol(self):
        segunda = self.crear_sesion()
        conflicto = Conflicto.objects.create(sesion_1=self.sesion, sesion_2=segunda,
            tipo=Conflicto.Tipo.AULA, descripcion='Cruce')
        urls = [reverse('conflictos:resolver', args=[conflicto.pk]),
                reverse('conflictos:revisar', args=[self.horario.pk])]
        admin = Administrador.objects.create_user(username='admin_permiso')
        self.client.force_login(admin)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 405)
        self.client.force_login(Estudiante.objects.create_user(username='est_permiso'))
        for url in urls:
            self.assertEqual(self.client.post(url).status_code, 302)
        self.client.logout()
        for url in urls:
            self.assertEqual(self.client.post(url).status_code, 302)
        conflicto.refresh_from_db()
        self.assertEqual(conflicto.estado, Conflicto.Estado.PENDIENTE)
        self.assertEqual(Conflicto.objects.count(), 1)

    def test_revisar_crea_registros_desde_cero(self):
        self.crear_sesion()
        self.assertFalse(Conflicto.objects.exists())
        self.client.force_login(Administrador.objects.create_user(username='admin_revision'))
        respuesta = self.client.post(reverse('conflictos:revisar', args=[self.horario.pk]))
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(Conflicto.objects.count(), 3)
