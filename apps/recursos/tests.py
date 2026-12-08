from datetime import time

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.horarios.models import Horario
from apps.horarios.services import DatosSesion, agregar_sesion, crear_horario
from apps.usuarios.models import Administrador, Docente, Estudiante

from .facade import recursos
from .interfaces import EspacioFisico, GestionaMatricula
from .models import (Aula, AulaLaboratorio, AulaTeorica, GrupoEstudiante,
                     Materia, Modalidad, TipoAula)


class Base(TestCase):
    def setUp(self):
        self.grupo = GrupoEstudiante.objects.create(
            periodo="2026-2", semestre=3, paralelo="a", cupo=2)
        self.poo = Materia.objects.create(
            codigo="POO-301", nombre="Programación OO", semestre=3,
            horas_semanales=4, tipo_aula=TipoAula.LABORATORIO)
        self.ana = Estudiante.objects.create_user(username="ana", semestre=3)
        self.luis = Estudiante.objects.create_user(username="luis", semestre=3)


class AulasTest(Base):
    def test_fabrica_crea_la_subclase_y_fija_el_tipo(self):
        lab = recursos.crear_aula(TipoAula.LABORATORIO, codigo="LAB-1",
                                  capacidad=30, numero_equipos=20)
        self.assertIsInstance(lab, AulaLaboratorio)
        self.assertEqual(lab.tipo, TipoAula.LABORATORIO)
        self.assertIsInstance(Aula.objects.get(codigo="LAB-1").especializado(),
                              AulaLaboratorio)

    def test_polimorfismo(self):
        teorica = AulaTeorica.objects.create(codigo="B-204", capacidad=40)
        lab = AulaLaboratorio.objects.create(codigo="LAB-2", capacidad=30,
                                             numero_equipos=20)
        self.assertEqual(teorica.capacidad_efectiva(), 40)
        self.assertEqual(lab.capacidad_efectiva(), 20)
        self.assertIn("Laboratorio", lab.describir())
        self.assertTrue(lab.admite(self.poo))
        self.assertFalse(teorica.admite(self.poo))
        self.assertIsInstance(lab, EspacioFisico)

    def test_materia_virtual_no_requiere_aula(self):
        self.poo.modalidad = Modalidad.VIRTUAL
        lab = AulaLaboratorio.objects.create(codigo="LAB-3")
        self.assertFalse(self.poo.requiere_aula())
        self.assertFalse(lab.admite(self.poo))

    def test_no_elimina_aula_usada_en_horarios(self):
        aula = AulaTeorica.objects.create(codigo="101")
        docente = Docente.objects.create_user(username="profe")
        agregar_sesion(crear_horario(periodo="2026-2", nombre="H"),
                       DatosSesion("Redes", docente, "3A", "101", 1, time(8), time(10)))
        with self.assertRaises(ValidationError):
            recursos.eliminar(aula)


class MatriculaTest(Base):
    def test_integrar_y_retirar(self):
        self.assertIsInstance(self.grupo, GestionaMatricula)
        recursos.integrar(self.grupo, self.ana)
        self.assertEqual(self.grupo.numero_estudiantes(), 1)
        recursos.retirar(self.grupo, self.ana)
        self.assertEqual(self.grupo.numero_estudiantes(), 0)

    def test_no_integra_dos_veces_ni_sin_cupo(self):
        recursos.integrar(self.grupo, self.ana)
        with self.assertRaises(ValidationError):
            recursos.integrar(self.grupo, self.ana)
        recursos.integrar(self.grupo, self.luis)
        tercero = Estudiante.objects.create_user(username="eva", semestre=3)
        with self.assertRaises(ValidationError):
            recursos.integrar(self.grupo, tercero)

    def test_un_grupo_por_periodo_y_mismo_semestre(self):
        otro = GrupoEstudiante.objects.create(periodo="2026-2", semestre=3, paralelo="B")
        recursos.integrar(self.grupo, self.ana)
        with self.assertRaises(ValidationError):
            recursos.integrar(otro, self.ana)
        primero = Estudiante.objects.create_user(username="beto", semestre=1)
        with self.assertRaises(ValidationError):
            recursos.integrar(otro, primero)

    def test_retirar_estudiante_que_no_esta(self):
        with self.assertRaises(ValidationError):
            recursos.retirar(self.grupo, self.ana)

    def test_inscribir_grupo(self):
        recursos.inscribir_grupo(self.grupo, self.poo)
        self.assertEqual(self.grupo.horas_semanales(), 4)
        otra_semestre = Materia.objects.create(codigo="CAL-1", nombre="Cálculo", semestre=1)
        bd = Materia.objects.create(codigo="BD-301", nombre="Bases", semestre=3)
        # Si una falla, no se inscribe ninguna (transacción)
        with self.assertRaises(ValidationError):
            recursos.inscribir_grupo(self.grupo, [bd, otra_semestre])
        self.assertEqual(self.grupo.materias.count(), 1)

    def test_no_elimina_grupo_con_estudiantes(self):
        recursos.integrar(self.grupo, self.ana)
        with self.assertRaises(ValidationError):
            recursos.eliminar(self.grupo)


class ReportesTest(Base):
    def setUp(self):
        super().setUp()
        AulaLaboratorio.objects.create(codigo="LAB-1", numero_equipos=25)
        recursos.inscribir_grupo(self.grupo, self.poo)
        recursos.integrar(self.grupo, self.ana)
        docente = Docente.objects.create_user(username="profe")
        horario = crear_horario(periodo="2026-2", nombre="Software")
        for dia in (1, 3):
            agregar_sesion(horario, DatosSesion(
                "Programación OO", docente, "3A", "LAB-1", dia, time(8), time(10)))
        horario.estado = Horario.Estado.PUBLICADO
        horario.save()

    def test_reporte_aulas(self):
        fila = recursos.reporte("aulas", periodo="2026-2")[0]
        self.assertEqual((fila.sesiones, fila.horas_ocupadas), (2, 4))

    def test_reporte_materias(self):
        fila = recursos.reporte("materias")[0]
        self.assertEqual(fila.horas_requeridas, 4)
        self.assertEqual(fila.horas_programadas, 4)
        self.assertEqual(fila.estado, "completa")

    def test_reporte_grupos(self):
        fila = recursos.reporte("grupos", periodo="2026-2")[0]
        self.assertEqual(fila.estudiantes, 1)
        self.assertEqual(fila.ocupacion, 50)
        self.assertEqual(fila.horas_programadas, 4)

    def test_tipo_invalido(self):
        with self.assertRaises(ValueError):
            recursos.reporte("docentes")

    def test_reporte_aulas_filtrado_por_tipo(self):
        filas = recursos.reporte("aulas", tipo=TipoAula.LABORATORIO)
        self.assertEqual([f.aula.codigo for f in filas], ["LAB-1"])
        self.assertEqual(recursos.reporte("aulas", tipo=TipoAula.TEORICA), [])

    def test_vista_reporte_aulas_con_filtro_tipo(self):
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        respuesta = self.client.get(reverse("recursos:reporte", args=["aulas"]),
                                    {"periodo": "", "tipo": "teorica"})
        self.assertEqual(respuesta.status_code, 200)


class VistasTest(Base):
    def test_paginas_cargan(self):
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        AulaTeorica.objects.create(codigo="B-1")
        nombres = [("recursos:inicio", []), ("recursos:materias", []),
                   ("recursos:aulas", []), ("recursos:grupos", []),
                   ("recursos:crear_materia", []), ("recursos:crear_grupo", []),
                   ("recursos:crear_aula", ["laboratorio"]),
                   ("recursos:grupo_detalle", [self.grupo.pk]),
                   ("recursos:reporte", ["aulas"]), ("recursos:reporte", ["materias"]),
                   ("recursos:reporte", ["grupos"])]
        for nombre, args in nombres:
            with self.subTest(nombre=nombre, args=args):
                self.assertEqual(self.client.get(reverse(nombre, args=args)).status_code, 200)

    def test_crear_aula_y_matricular_desde_vistas(self):
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        self.client.post(reverse("recursos:crear_aula", args=["teorica"]),
                         {"codigo": "A-112", "capacidad": 35, "activa": "on"})
        self.assertTrue(AulaTeorica.objects.filter(codigo="A-112").exists())
        self.client.post(reverse("recursos:integrar", args=[self.grupo.pk]),
                         {"estudiante": self.ana.pk})
        self.client.post(reverse("recursos:inscribir_grupo", args=[self.grupo.pk]),
                         {"materias": [self.poo.pk]})
        self.assertEqual(self.grupo.estudiantes.count(), 1)
        self.assertEqual(self.grupo.materias.count(), 1)

    def test_editar_materia_y_eliminar(self):
        self.client.force_login(Administrador.objects.create_user(username="admin"))
        url = reverse("recursos:editar_materia", args=[self.poo.pk])
        self.client.post(url, {"codigo": "POO-301", "nombre": "POO", "semestre": 3,
                               "horas_semanales": 6, "modalidad": "presencial",
                               "tipo_aula": "laboratorio", "activa": "on"})
        self.poo.refresh_from_db()
        self.assertEqual(self.poo.horas_semanales, 6)
        self.client.post(reverse("recursos:eliminar_materia", args=[self.poo.pk]))
        self.assertFalse(Materia.objects.exists())
