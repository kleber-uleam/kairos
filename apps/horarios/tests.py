from datetime import time

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.recursos.models import (AulaLaboratorio, AulaTeorica, GrupoEstudiante,
                                  Materia, TipoAula)
from apps.usuarios.models import Administrador, Docente, Estudiante, Usuario

from .facade import horarios
from .forms import SesionClaseForm
from .models import Horario, SesionClase
from .patrones.estado_horario import estado_de
from .patrones.mediador_sesion import MediadorSesion
from .selectors import por_estudiante, por_profesor
from .services import publicar_horario


class BaseHorario(TestCase):
    def setUp(self):
        self.grupo = GrupoEstudiante.objects.create(
            periodo="2026-2", semestre=3, paralelo="a", cupo=30)
        self.estudiante = Estudiante.objects.create_user(username="est", semestre=3)
        self.grupo.estudiantes.add(self.estudiante)
        self.horario = Horario.objects.create(
            periodo="2026-2", nombre="Horario 2026-2",
            estado=Horario.Estado.PUBLICADO)
        docente = Docente.objects.create_user(username="doc")
        for dia in (1, 2):
            SesionClase.objects.create(
                horario=self.horario, materia="Programación OO", profesor=docente,
                grupo="3A", aula="LAB-1", dia=dia,
                hora_inicio=time(7), hora_fin=time(9))
        SesionClase.objects.create(
            horario=self.horario, materia="Compiladores", profesor=docente,
            grupo="4A", aula="A-101", dia=3,
            hora_inicio=time(7), hora_fin=time(9))


class SelectoresTest(BaseHorario):
    def test_por_estudiante_devuelve_las_sesiones_de_su_grupo(self):
        sesiones = por_estudiante(self.estudiante)   # grupo 3A
        self.assertEqual(sesiones.count(), 2)

    def test_por_estudiante_sin_grupo_no_falla(self):
        sin_grupo = Estudiante.objects.create_user(username="solo")
        self.assertEqual(por_estudiante(sin_grupo).count(), 0)


class VistasHorarioTest(BaseHorario):
    def test_lista_carga(self):
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        self.assertEqual(self.client.get(reverse("horarios:lista")).status_code, 200)

    def test_rejilla_muestra_materias(self):
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        respuesta = self.client.get(reverse("horarios:rejilla", args=[self.horario.pk]))
        self.assertContains(respuesta, "Programación OO")

    def test_rejilla_no_usa_la_clase_del_sistema_de_columnas(self):
        # .rejilla es el sistema de columnas (display: grid) de base.css;
        # si la tabla semanal la usa, los días y las sesiones se desarman.
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        respuesta = self.client.get(reverse("horarios:rejilla", args=[self.horario.pk]))
        self.assertContains(respuesta, '<table class="rejilla-semanal">')
        self.assertNotContains(respuesta, '<table class="rejilla">')


class ConsultasTest(TestCase):
    def setUp(self):
        self.docente = Docente.objects.create_user(username="docente")
        self.grupo = GrupoEstudiante.objects.create(
            periodo="2026-2", semestre=3, paralelo="a", cupo=30)
        self.estudiante = Estudiante.objects.create_user(username="est", semestre=3)
        self.grupo.estudiantes.add(self.estudiante)
        self.horario = Horario.objects.create(
            periodo="2026-2", nombre="Horario 2026-2",
            estado=Horario.Estado.PUBLICADO)
        for dia in (1, 2):
            SesionClase.objects.create(
                horario=self.horario, materia="Programación OO",
                profesor=self.docente, grupo="3A", aula="LAB-1", dia=dia,
                hora_inicio=time(7), hora_fin=time(9))

    def test_por_profesor_acepta_username(self):
        self.assertEqual(por_profesor("docente").count(), 2)

    def test_facade_consulta_estudiante(self):
        self.assertEqual(horarios.consultar("estudiante", self.estudiante).count(), 2)

    def test_facade_rechaza_tipo_desconocido(self):
        with self.assertRaises(ValueError):
            horarios.consultar("docentes", "x")

    def test_vista_consulta_filtra_por_grupo(self):
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        respuesta = self.client.get(reverse("horarios:consulta"),
                                    {"tipo": "grupo", "valor": "3A"})
        self.assertContains(respuesta, "Programación OO")

    def test_vista_consulta_sin_parametros_muestra_formulario(self):
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        self.assertEqual(self.client.get(reverse("horarios:consulta")).status_code, 200)


class MediadorTest(TestCase):
    def setUp(self):
        self.docente = Docente.objects.create_user(username="doc")
        self.otro = Docente.objects.create_user(username="otro")
        self.horario = Horario.objects.create(periodo="2026-2", nombre="Horario 2026-2")
        self.materia = Materia.objects.create(
            codigo="SD-601", nombre="Sistemas Distribuidos", semestre=6,
            horas_semanales=4, tipo_aula=TipoAula.LABORATORIO)
        self.grupo = GrupoEstudiante.objects.create(
            periodo="2026-2", semestre=6, paralelo="a", cupo=40)
        for indice in range(40):
            self.grupo.estudiantes.add(Estudiante.objects.create_user(
                username=f"est{indice}", semestre=6))
        self.sesion = SesionClase.objects.create(
            horario=self.horario, materia="Sistemas Distribuidos",
            profesor=self.docente, grupo="6A", aula="LAB-1", dia=1,
            hora_inicio=time(7), hora_fin=time(9))
        SesionClase.objects.create(
            horario=self.horario, materia="Sistemas Distribuidos",
            profesor=self.docente, grupo="6A", aula="LAB-2", dia=1,
            hora_inicio=time(9), hora_fin=time(11))
        AulaLaboratorio.objects.create(codigo="LAB-CHICO", capacidad=40,
                                       numero_equipos=10)
        AulaTeorica.objects.create(codigo="AULA-TEORICA", capacidad=40)
        AulaLaboratorio.objects.create(codigo="LAB-1", capacidad=40,
                                       numero_equipos=40)
        AulaLaboratorio.objects.create(codigo="AULA-OCUPADA", capacidad=40,
                                       numero_equipos=30)
        SesionClase.objects.create(
            horario=self.horario, materia="Otra", profesor=self.otro,
            grupo="7A", aula="AULA-OCUPADA", dia=1,
            hora_inicio=time(7), hora_fin=time(9))

    def test_mover_a_franja_libre_actualiza_la_sesion(self):
        sesion = MediadorSesion().mover(self.sesion, dia=2, hora_inicio=time(10),
                                        hora_fin=time(12))
        self.assertEqual((sesion.dia, sesion.hora_inicio), (2, time(10)))

    def test_mover_sobre_otra_sesion_falla(self):
        with self.assertRaises(ValidationError):
            MediadorSesion().mover(self.sesion, hora_inicio=time(9), hora_fin=time(11))

    def test_mover_fuera_de_disponibilidad_del_docente_falla(self):
        self.docente.agregar_disponibilidad(3, time(7), time(9))
        with self.assertRaises(ValidationError) as error:
            MediadorSesion().mover(self.sesion, dia=3, hora_inicio=time(15),
                                   hora_fin=time(17))
        self.assertIn("disponib", " ".join(error.exception.messages).lower())

    def test_movimiento_sin_disponibilidad_declarada_se_permite(self):
        # Review Focus 5
        MediadorSesion().mover(self.sesion, dia=2, hora_inicio=time(10),
                               hora_fin=time(12))
        self.assertEqual(SesionClase.objects.get(pk=self.sesion.pk).dia, 2)

    def test_mover_a_aula_de_capacidad_insuficiente_falla(self):
        with self.assertRaises(ValidationError):
            MediadorSesion().mover(self.sesion, aula="LAB-CHICO")   # 10 equipos, grupo de 40

    def test_mover_a_aula_de_tipo_incorrecto_falla(self):
        with self.assertRaises(ValidationError):
            MediadorSesion().mover(self.sesion, aula="AULA-TEORICA")  # materia de laboratorio

    def test_mover_sesion_con_aula_fuera_del_catalogo_no_falla(self):
        # Review Focus 3
        sesion = SesionClase.objects.create(
            horario=self.horario, materia="Sistemas Distribuidos",
            profesor=self.docente, grupo="6A", aula="101", dia=1,
            hora_inicio=time(11), hora_fin=time(13))
        MediadorSesion().mover(sesion, dia=2)
        self.assertEqual(SesionClase.objects.get(pk=sesion.pk).dia, 2)

    def test_alternativas_excluye_aulas_ocupadas(self):
        codigos = [a["codigo"] for a in MediadorSesion().alternativas(self.sesion)]
        self.assertNotIn("AULA-OCUPADA", codigos)

    def test_mover_horario_publicado_falla(self):
        self.horario.estado = Horario.Estado.PUBLICADO
        self.horario.save()
        with self.assertRaises(ValidationError):
            MediadorSesion().mover(self.sesion, dia=2)


class FormularioSesionTest(TestCase):
    """Una sesión solo puede quedar a cargo de un docente activo."""

    def setUp(self):
        self.docente = Docente.objects.create_user(
            username="doc", estado=Usuario.Estado.ACTIVA)
        self.docente_pendiente = Docente.objects.create_user(username="doc.pendiente")
        self.estudiante = Estudiante.objects.create_user(username="est")
        self.horario = Horario.objects.create(periodo="2026-2", nombre="Borrador")

    def datos(self, profesor):
        return {"materia": "Redes", "profesor": profesor.pk, "grupo": "6A",
                "aula": "A-101", "dia": 1,
                "hora_inicio": "07:00", "hora_fin": "09:00"}

    def test_el_campo_profesor_solo_ofrece_docentes_activos(self):
        opciones = list(SesionClaseForm().fields["profesor"].queryset)
        self.assertEqual(opciones, [self.docente])

    def test_formulario_rechaza_un_estudiante_como_profesor(self):
        form = SesionClaseForm(data=self.datos(self.estudiante))
        self.assertFalse(form.is_valid())
        self.assertIn("profesor", form.errors)

    def test_la_vista_no_guarda_una_sesion_sin_docente(self):
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        respuesta = self.client.post(
            reverse("horarios:agregar_sesion", args=[self.horario.pk]),
            self.datos(self.estudiante))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(self.horario.sesiones.exists())

    def test_el_mediador_exige_un_docente_al_mover(self):
        sesion = SesionClase.objects.create(
            horario=self.horario, materia="Redes", profesor=self.estudiante,
            grupo="6A", aula="A-101", dia=1,
            hora_inicio=time(7), hora_fin=time(9))
        with self.assertRaises(ValidationError) as error:
            MediadorSesion().mover(sesion, dia=2)
        self.assertIn("docente", " ".join(error.exception.messages).lower())
        self.assertEqual(SesionClase.objects.get(pk=sesion.pk).dia, 1)


class EstadoHorarioTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.horario_publicado = Horario.objects.create(
            periodo="2026-2", nombre="Publicado",
            estado=Horario.Estado.PUBLICADO)

    def test_borrador_puede_editarse_y_publicarse(self):
        estado = estado_de(Horario(estado="borrador"))
        self.assertTrue(estado.puede_editar() and estado.puede_publicar())

    def test_publicado_no_se_edita_ni_se_republica(self):
        estado = estado_de(Horario(estado="publicado"))
        self.assertFalse(estado.puede_editar())
        self.assertFalse(estado.puede_publicar())
        self.assertEqual(estado.transiciones(), ("archivado",))

    def test_publicar_horario_publicado_usa_el_estado(self):
        with self.assertRaises(ValidationError):
            publicar_horario(self.horario_publicado)

    def test_archivado_no_publica(self):
        self.assertFalse(estado_de(Horario(estado="archivado")).puede_publicar())


class AccesoHorariosTest(BaseHorario):
    """Regla de acceso: lo publicado lo abre cualquier usuario con sesión; un
    borrador solo la administración y el docente titular."""

    def setUp(self):
        super().setUp()
        self.administrador = Administrador.objects.create_user(username="admin")
        self.titular = self.horario.sesiones.first().profesor
        self.ajeno = Docente.objects.create_user(username="ajeno")
        self.borrador = Horario.objects.create(
            periodo="2027-1", nombre="Borrador 2027-1")
        SesionClase.objects.create(
            horario=self.borrador, materia="Redes", profesor=self.titular,
            grupo="3A", aula="LAB-1", dia=1, hora_inicio=time(7), hora_fin=time(9))

    def test_estudiante_no_abre_el_borrador_por_url(self):
        self.client.force_login(self.estudiante)
        respuesta = self.client.get(
            reverse("horarios:detalle", args=[self.borrador.pk]), follow=True)
        self.assertRedirects(respuesta, reverse("horarios:lista"))
        self.assertContains(respuesta, "No tienes permiso para ver este horario.")

    def test_estudiante_no_abre_la_rejilla_del_borrador(self):
        self.client.force_login(self.estudiante)
        respuesta = self.client.get(
            reverse("horarios:rejilla", args=[self.borrador.pk]), follow=True)
        self.assertRedirects(respuesta, reverse("horarios:lista"))
        self.assertContains(respuesta, "No tienes permiso")

    def test_estudiante_conserva_el_acceso_a_lo_publicado(self):
        self.client.force_login(self.estudiante)
        self.assertContains(
            self.client.get(reverse("horarios:detalle", args=[self.horario.pk])),
            "Programación OO")
        self.assertEqual(self.client.get(
            reverse("horarios:rejilla", args=[self.horario.pk])).status_code, 200)

    def test_titular_abre_su_borrador(self):
        self.client.force_login(self.titular)
        self.assertContains(
            self.client.get(reverse("horarios:detalle", args=[self.borrador.pk])),
            "Borrador 2027-1")
        self.assertEqual(self.client.get(
            reverse("horarios:rejilla", args=[self.borrador.pk])).status_code, 200)

    def test_docente_ajeno_no_abre_el_borrador(self):
        self.client.force_login(self.ajeno)
        respuesta = self.client.get(
            reverse("horarios:detalle", args=[self.borrador.pk]))
        self.assertEqual(respuesta.status_code, 302)

    def test_administrador_abre_el_borrador(self):
        self.client.force_login(self.administrador)
        self.assertContains(
            self.client.get(reverse("horarios:detalle", args=[self.borrador.pk])),
            "Borrador 2027-1")

    def test_listado_oculta_borradores_a_quien_no_es_titular(self):
        self.client.force_login(self.estudiante)
        self.assertNotContains(self.client.get(reverse("horarios:lista")),
                               "Borrador 2027-1")
        self.client.force_login(self.ajeno)
        self.assertNotContains(self.client.get(reverse("horarios:lista")),
                               "Borrador 2027-1")
        self.client.force_login(self.administrador)
        self.assertContains(self.client.get(reverse("horarios:lista")),
                            "Borrador 2027-1")
        self.client.force_login(self.titular)
        self.assertContains(self.client.get(reverse("horarios:lista")),
                            "Borrador 2027-1")

    def test_exportar_borrador_queda_bloqueado(self):
        self.client.force_login(self.estudiante)
        respuesta = self.client.get(
            reverse("horarios:exportar", args=[self.borrador.pk]) + "?formato=csv",
            follow=True)
        self.assertRedirects(respuesta, reverse("horarios:lista"))
        self.assertContains(respuesta, "No tienes permiso")


class BotonNuevoHorarioTest(BaseHorario):
    """El alta e importación son solo de administración: sus botones no se
    muestran a docente ni a estudiante."""

    def test_administrador_ve_el_boton(self):
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        respuesta = self.client.get(reverse("horarios:lista"))
        self.assertContains(respuesta, "Nuevo horario")
        self.assertContains(respuesta, "Importar")

    def test_docente_y_estudiante_no_ven_el_boton(self):
        docente = self.horario.sesiones.first().profesor
        for usuario, rol in ((docente, "docente"), (self.estudiante, "estudiante")):
            with self.subTest(rol=rol):
                self.client.force_login(usuario)
                respuesta = self.client.get(reverse("horarios:lista"))
                self.assertNotContains(respuesta, "Nuevo horario")
                self.assertNotContains(respuesta, "Importar")
