from datetime import time, timedelta
from io import StringIO
from unittest.mock import Mock

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.horarios.models import Horario, SesionClase
from apps.usuarios.models import Administrador, Docente, Estudiante
from .models import Conflicto
from .services import ConflictosFacade, conflictos
from .patrones.clasificacion import PrioridadPorTipo


class AuditoriaExtraTest(TestCase):
    def setUp(self):
        self.docente = Docente.objects.create_user(username='docente_extra')
        self.horario = Horario.objects.create(periodo='2026-2', nombre='Software')
        self.a = self.sesion(self.horario)
        self.b = self.sesion(self.horario, materia='Redes')

    def sesion(self, horario, **cambios):
        datos = dict(horario=horario, materia='Programación', profesor=self.docente,
                     grupo='A', aula='101', dia=1, hora_inicio=time(8), hora_fin=time(10))
        datos.update(cambios)
        return SesionClase.objects.create(**datos)

    def registro(self, tipo='aula'):
        return Conflicto.objects.create(sesion_1=self.a, sesion_2=self.b,
                                        tipo=tipo, descripcion='Cruce')

    def iniciar_admin(self):
        self.client.force_login(Administrador.objects.create_user(username='admin_extra'))

    def test_fachada_delega_persistencia(self):
        registro = self.registro()
        self.b.aula = '102'
        self.b.save(update_fields=['aula'])
        repositorio = Mock()
        repositorio.obtener_para_resolver.return_value = registro
        registro.sesion_2 = self.b
        fachada = ConflictosFacade(repositorio=repositorio)
        fachada.resolver(registro)
        repositorio.obtener_para_resolver.assert_called_once_with(registro.pk)
        repositorio.guardar.assert_called_once_with(registro, ['estado', 'fecha_resolucion'])
        registro.refresh_from_db()
        self.assertEqual(registro.estado, Conflicto.Estado.PENDIENTE)

    def test_state_transiciones(self):
        from .patrones.estados import estado_de
        registro = self.registro()
        self.assertEqual(estado_de(registro).al_detectar(registro), [])
        self.assertEqual(estado_de(registro).al_confirmar(registro), ['estado', 'fecha_resolucion'])
        self.assertEqual(registro.estado, Conflicto.Estado.RESUELTO)
        fecha = registro.fecha_resolucion
        self.assertEqual(estado_de(registro).al_confirmar(registro), [])
        self.assertEqual(registro.fecha_resolucion, fecha)
        self.assertEqual(estado_de(registro).al_detectar(registro), ['estado', 'fecha_resolucion'])
        self.assertEqual(registro.estado, Conflicto.Estado.PENDIENTE)
        self.assertIsNone(registro.fecha_resolucion)

    def test_filtros_invalidos_devuelven_400(self):
        self.iniciar_admin()
        for filtro in ({'tipo': 'desconocido'}, {'estado': 'desconocido'}):
            with self.subTest(filtro=filtro):
                respuesta = self.client.get(reverse('conflictos:lista'), filtro)
                self.assertEqual(respuesta.status_code, 400)

    def test_lista_filtra_por_periodo(self):
        self.registro()
        otro = Horario.objects.create(periodo='2027-1', nombre='Otro')
        Conflicto.objects.create(sesion_1=self.sesion(otro), sesion_2=self.sesion(otro),
                                tipo='aula', descripcion='Cruce de otro periodo')
        self.iniciar_admin()
        respuesta = self.client.get(reverse('conflictos:lista'), {'periodo': '2026-2'})
        self.assertContains(respuesta, 'Cruce')
        self.assertNotContains(respuesta, 'Cruce de otro periodo')
        self.assertEqual(len(respuesta.context['filas']), 1)

    def test_resumen_respeta_filtros(self):
        self.registro('aula')
        self.registro('grupo')
        self.iniciar_admin()
        respuesta = self.client.get(reverse('conflictos:lista'), {'tipo': 'aula'})
        self.assertEqual(respuesta.context['total'], 1)
        self.assertEqual(respuesta.context['resumen'], {'docente': 0, 'grupo': 0, 'aula': 1})

    def test_csv_filtrado_y_protegido(self):
        import csv
        registro = self.registro('aula')
        registro.descripcion = '=1+1'
        registro.save(update_fields=['descripcion'])
        self.registro('grupo')
        self.iniciar_admin()
        respuesta = self.client.get(reverse('conflictos:exportar'), {'tipo': 'aula'})
        self.assertEqual(respuesta.status_code, 200)
        filas = list(csv.reader(StringIO(respuesta.content.decode('utf-8'))))
        self.assertEqual(len(filas), 2)
        self.assertEqual(filas[1][-1], "'=1+1")
        self.client.force_login(Estudiante.objects.create_user(username='est_extra'))
        self.assertEqual(self.client.get(reverse('conflictos:exportar')).status_code, 302)

    def test_consulta_precarga_docentes(self):
        self.registro()
        self.registro('grupo')
        with self.assertNumQueries(1):
            datos = [(c.sesion_1.profesor.username, c.sesion_2.profesor.username,
                      c.sesion_1.horario.periodo) for c in conflictos.consultar()]
        self.assertEqual(len(datos), 2)

    def test_restricciones_de_pares_en_base_de_datos(self):
        from django.db import IntegrityError, transaction
        self.registro()
        for a, b in ((self.a, self.b), (self.b, self.a), (self.a, self.a)):
            with self.subTest(a=a.pk, b=b.pk):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Conflicto.objects.create(sesion_1=a, sesion_2=b, tipo='aula', descripcion='Duplicado')
        self.assertEqual(Conflicto.objects.count(), 1)

    def test_resolucion_repetida_conserva_fecha(self):
        registro = self.registro()
        self.b.aula = '102'
        self.b.save(update_fields=['aula'])
        primera = conflictos.resolver(registro)
        fecha = primera.fecha_resolucion
        self.assertIsNotNone(fecha)
        segunda = conflictos.resolver(registro)
        self.assertEqual(segunda.fecha_resolucion, fecha)
        self.assertEqual(segunda.estado, Conflicto.Estado.RESUELTO)

    def test_comando_revisar_filtra_periodo_y_no_duplica(self):
        from django.core.management import call_command
        otro = Horario.objects.create(periodo='2027-1', nombre='Otro')
        self.sesion(otro)
        self.sesion(otro)
        for _ in range(2):
            salida = StringIO()
            call_command('revisar_conflictos', periodo='2026-2', stdout=salida)
            self.assertIn('Conflictos encontrados: 3', salida.getvalue())
        self.assertEqual(Conflicto.objects.count(), 3)
        self.assertFalse(Conflicto.objects.filter(sesion_1__horario=otro).exists())

    def test_orden_prioridad_y_fecha(self):
        reciente = timezone.now()
        antiguo = reciente - timedelta(days=1)
        docente = Conflicto(tipo='docente', fecha_deteccion=antiguo)
        grupo = Conflicto(tipo='grupo', fecha_deteccion=reciente)
        aula = Conflicto(tipo='aula', fecha_deteccion=reciente + timedelta(days=1))
        self.assertEqual(PrioridadPorTipo().ordenar([aula, docente, grupo]), [grupo, docente, aula])
