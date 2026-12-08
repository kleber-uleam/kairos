from datetime import time

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.horarios.models import Horario
from apps.horarios.services import DatosSesion, agregar_sesion, crear_horario
from apps.usuarios.models import Administrador, Docente, Estudiante

from . import selectors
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


class AdminBase(TestCase):
    """Base con un administrador con sesión iniciada y un docente."""

    def setUp(self):
        self.admin = Administrador.objects.create_user(username="admin")
        self.client.force_login(self.admin)
        self.docente = Docente.objects.create_user(username="profe")

    def publicar_sesion(self, materia="POO", aula="LAB-1", dia=2, inicio=8, fin=10):
        horario = crear_horario(periodo="2026-2", nombre="Software")
        agregar_sesion(horario, DatosSesion(materia, self.docente, "3A", aula, dia,
                                            time(inicio), time(fin)))
        horario.estado = Horario.Estado.PUBLICADO
        horario.save()
        return horario


class MateriasAvanzadoTest(AdminBase):
    def datos(self, **cambios):
        datos = {"codigo": "POO", "nombre": "POO", "semestre": 3, "horas_semanales": 4,
                 "modalidad": "presencial", "tipo_aula": "teorica", "activa": "on"}
        datos.update(cambios)
        return datos

    def test_asignar_docentes_capacitados(self):
        self.client.post(reverse("recursos:crear_materia"), self.datos(docentes=[self.docente.pk]))
        materia = Materia.objects.get(codigo="POO")
        self.assertTrue(materia.puede_dictarla(self.docente))

    def test_prerrequisitos_directos_e_indirectos(self):
        p1 = Materia.objects.create(codigo="P1", nombre="Prog 1", semestre=1)
        p2 = Materia.objects.create(codigo="P2", nombre="Prog 2", semestre=2)
        p3 = Materia.objects.create(codigo="P3", nombre="Prog 3", semestre=3)
        p2.prerrequisitos.add(p1)
        p3.prerrequisitos.add(p2)
        self.assertEqual(set(p3.todos_los_prerrequisitos()), {p1, p2})

    def test_prerrequisito_que_forma_ciclo_se_rechaza(self):
        p1 = Materia.objects.create(codigo="P1", nombre="Prog 1", semestre=1)
        p2 = Materia.objects.create(codigo="P2", nombre="Prog 2", semestre=2)
        p2.prerrequisitos.add(p1)
        respuesta = self.client.post(reverse("recursos:editar_materia", args=[p1.pk]),
                                     self.datos(codigo="P1", semestre=1, prerrequisitos=[p2.pk]))
        self.assertContains(respuesta, "se formaría un ciclo")
        self.assertFalse(p1.prerrequisitos.exists())

    def test_prerrequisito_debe_ser_de_semestre_anterior(self):
        otra = Materia.objects.create(codigo="X", nombre="X", semestre=3)
        nueva = Materia(codigo="Y", nombre="Y", semestre=3)
        with self.assertRaises(ValidationError):
            nueva.validar_prerrequisitos([otra])

    def test_codigo_normalizado_y_sin_repetidos(self):
        materia = Materia.objects.create(codigo="  poo 301 ", nombre="POO", semestre=3)
        self.assertEqual(materia.codigo, "POO-301")
        respuesta = self.client.post(reverse("recursos:crear_materia"), self.datos(codigo="poo-301"))
        self.assertContains(respuesta, "Ya existe un registro con el código POO-301")

    def test_materia_virtual_no_pide_laboratorio(self):
        respuesta = self.client.post(reverse("recursos:crear_materia"),
                                     self.datos(modalidad="virtual", tipo_aula="laboratorio"))
        self.assertContains(respuesta, "debe ser presencial")

    def test_buscar_por_codigo_o_nombre(self):
        Materia.objects.create(codigo="POO-301", nombre="Programación OO", semestre=3)
        Materia.objects.create(codigo="BD-302", nombre="Bases de Datos", semestre=3)
        respuesta = self.client.get(reverse("recursos:materias"), {"q": "program"})
        self.assertContains(respuesta, "POO-301")
        self.assertNotContains(respuesta, "BD-302")

    def test_detalle_de_materia(self):
        previa = Materia.objects.create(codigo="P1", nombre="Prog 1", semestre=1)
        materia = Materia.objects.create(codigo="P2", nombre="Prog 2", semestre=2)
        materia.prerrequisitos.add(previa)
        materia.docentes.add(self.docente)
        grupo = GrupoEstudiante.objects.create(periodo="2026-2", semestre=2, paralelo="A")
        grupo.materias.add(materia)
        respuesta = self.client.get(reverse("recursos:materia_detalle", args=[materia.pk]))
        for texto in ("profe", "P1 - Prog 1", "2A"):
            self.assertContains(respuesta, texto)

    def test_paginacion_conserva_filtros(self):
        for i in range(25):
            Materia.objects.create(codigo=f"M{i:02d}", nombre=f"Materia {i:02d}", semestre=1)
        respuesta = self.client.get(reverse("recursos:materias"), {"semestre": 1})
        self.assertContains(respuesta, "Página 1 de 2")
        self.assertContains(respuesta, "semestre=1&pagina=2")


class AulasYGruposAvanzadoTest(AdminBase):
    def test_laboratorio_sin_equipos_no_se_crea(self):
        respuesta = self.client.post(reverse("recursos:crear_aula", args=["laboratorio"]),
                                     {"codigo": "LAB-9", "capacidad": 30, "numero_equipos": 0,
                                      "activa": "on"})
        self.assertContains(respuesta, "al menos 1 equipo")
        self.assertFalse(Aula.objects.exists())

    def test_activar_y_desactivar_aula(self):
        aula = AulaTeorica.objects.create(codigo="A1")
        self.client.post(reverse("recursos:alternar_aula", args=[aula.pk]))
        aula.refresh_from_db()
        self.assertFalse(aula.activa)
        self.client.post(reverse("recursos:alternar_aula", args=[aula.pk]))
        aula.refresh_from_db()
        self.assertTrue(aula.activa)

    def test_detalle_de_aula_muestra_su_ocupacion(self):
        aula = AulaLaboratorio.objects.create(codigo="LAB-1", numero_equipos=25)
        self.publicar_sesion()
        respuesta = self.client.get(reverse("recursos:aula_detalle", args=[aula.pk]))
        self.assertContains(respuesta, "rejilla-semanal")
        self.assertContains(respuesta, "1 sesión")

    def test_aulas_libres_excluye_ocupadas_e_inactivas(self):
        AulaLaboratorio.objects.create(codigo="LAB-1", numero_equipos=25)
        AulaTeorica.objects.create(codigo="B-204")
        AulaTeorica.objects.create(codigo="B-999", activa=False)
        self.publicar_sesion()
        libres = selectors.aulas_libres(2, time(9), time(11))
        self.assertEqual([a.codigo for a in libres], ["B-204"])
        self.assertIn("LAB-1", [a.codigo for a in selectors.aulas_libres(2, time(10), time(12))])

    def test_aulas_libres_por_capacidad_minima(self):
        AulaLaboratorio.objects.create(codigo="LAB-2", capacidad=40, numero_equipos=20)
        AulaTeorica.objects.create(codigo="B-1", capacidad=35)
        libres = selectors.aulas_libres(1, time(7), time(9), capacidad_minima=30)
        self.assertEqual([a.codigo for a in libres], ["B-1"])

    def test_cupo_no_baja_de_los_inscritos(self):
        grupo = GrupoEstudiante.objects.create(periodo="2026-2", semestre=3, paralelo="A", cupo=5)
        for nombre in ("e1", "e2", "e3"):
            grupo.integrar(Estudiante.objects.create_user(username=nombre, semestre=3))
        respuesta = self.client.post(reverse("recursos:editar_grupo", args=[grupo.pk]), {
            "periodo": "2026-2", "semestre": 3, "paralelo": "A", "jornada": "matutina",
            "cupo": 2})
        self.assertContains(respuesta, "ya tiene 3 estudiantes")

    def test_copiar_grupos_a_otro_periodo(self):
        materia = Materia.objects.create(codigo="POO", nombre="POO", semestre=3)
        grupo = GrupoEstudiante.objects.create(periodo="2026-2", semestre=3, paralelo="A", cupo=30)
        grupo.materias.add(materia)
        grupo.integrar(Estudiante.objects.create_user(username="x", semestre=3))
        creados, omitidos = recursos.copiar_grupos("2026-2", "2027-1")
        nuevo = GrupoEstudiante.objects.get(periodo="2027-1")
        self.assertEqual((creados, omitidos), (1, 0))
        self.assertEqual((nuevo.cupo, list(nuevo.materias.all()), nuevo.numero_estudiantes()),
                         (30, [materia], 0))
        self.assertEqual(recursos.copiar_grupos("2026-2", "2027-1"), (0, 1))

    def test_acciones_masivas_del_admin(self):
        from django.contrib.auth import get_user_model
        self.client.force_login(get_user_model().objects.create_superuser("root", "r@r.ec", "x"))
        a = AulaTeorica.objects.create(codigo="A1")
        b = AulaTeorica.objects.create(codigo="A2")
        self.client.post("/admin/recursos/aulateorica/",
                         {"action": "desactivar", "_selected_action": [a.pk, b.pk]})
        self.assertEqual(AulaTeorica.objects.filter(activa=False).count(), 2)


class MatriculaYReportesAvanzadoTest(AdminBase):
    def setUp(self):
        super().setUp()
        self.grupo = GrupoEstudiante.objects.create(periodo="2026-2", semestre=3, paralelo="A",
                                                    cupo=2)

    def test_integrar_varios_es_todo_o_nada(self):
        estudiantes = [Estudiante.objects.create_user(username=f"v{i}", semestre=3)
                       for i in range(3)]
        with self.assertRaises(ValidationError):
            recursos.integrar_varios(self.grupo, estudiantes)  # 3 estudiantes, cupo 2
        self.assertEqual(self.grupo.numero_estudiantes(), 0)
        recursos.integrar_varios(self.grupo, estudiantes[:2])
        self.assertEqual(self.grupo.numero_estudiantes(), 2)

    def test_historial_registra_quien_y_que(self):
        estudiante = Estudiante.objects.create_user(username="hh", semestre=3)
        self.client.post(reverse("recursos:integrar", args=[self.grupo.pk]),
                         {"estudiante": estudiante.pk})
        self.client.post(reverse("recursos:retirar", args=[self.grupo.pk, estudiante.pk]))
        self.assertEqual(list(self.grupo.movimientos.values_list("accion", "realizado_por_id")),
                         [("retirar", self.admin.pk), ("integrar", self.admin.pk)])

    def test_inscribir_en_todas_las_materias_del_semestre(self):
        Materia.objects.create(codigo="A", nombre="A", semestre=3)
        Materia.objects.create(codigo="B", nombre="B", semestre=3)
        Materia.objects.create(codigo="C", nombre="C", semestre=3, activa=False)
        Materia.objects.create(codigo="D", nombre="D", semestre=1)
        recursos.inscribir_en_todas(self.grupo)
        self.assertEqual(sorted(self.grupo.materias.values_list("codigo", flat=True)), ["A", "B"])
        with self.assertRaises(ValidationError):
            recursos.inscribir_en_todas(self.grupo)

    def test_estudiante_consulta_su_matricula(self):
        materia = Materia.objects.create(codigo="POO", nombre="Programación OO", semestre=3)
        self.grupo.materias.add(materia)
        estudiante = Estudiante.objects.create_user(username="ana", semestre=3)
        self.grupo.integrar(estudiante)
        self.client.force_login(estudiante)
        respuesta = self.client.get(reverse("recursos:mi_matricula"))
        self.assertContains(respuesta, "Grupo 3A")
        self.assertContains(respuesta, "Programación OO")

    def test_exportar_reporte_a_csv(self):
        AulaLaboratorio.objects.create(codigo="LAB-1", numero_equipos=25)
        self.publicar_sesion()
        respuesta = self.client.get(reverse("recursos:reporte", args=["aulas"]),
                                    {"formato": "csv"})
        texto = respuesta.content.decode("utf-8-sig")
        self.assertIn("Código,Descripción", texto)
        self.assertIn("LAB-1", texto)
        self.assertIn("attachment", respuesta["Content-Disposition"])

    def test_ocupacion_semanal_del_aula(self):
        AulaLaboratorio.objects.create(codigo="LAB-1", numero_equipos=25)
        self.publicar_sesion()  # 2 h de 84 posibles
        self.assertEqual(recursos.reporte("aulas")[0].ocupacion, 2.4)

    def test_materias_sin_docente(self):
        con = Materia.objects.create(codigo="A", nombre="Con", semestre=1)
        con.docentes.add(self.docente)
        Materia.objects.create(codigo="B", nombre="Sin", semestre=1)
        filas = recursos.reporte("materias", sin_docente=True)
        self.assertEqual([f.materia.codigo for f in filas], ["B"])

    def test_reporte_de_matricula_ordenado_por_apellido(self):
        self.grupo.integrar(Estudiante.objects.create_user(username="zoe", last_name="Zambrano",
                                                           semestre=3))
        self.grupo.integrar(Estudiante.objects.create_user(username="ana", last_name="Alava",
                                                           semestre=3))
        filas = recursos.reporte("matricula", periodo="2026-2")
        self.assertEqual([f.estudiante.username for f in filas], ["ana", "zoe"])

    def test_avisos_en_la_portada(self):
        Materia.objects.create(codigo="X", nombre="X", semestre=1)
        AulaTeorica.objects.create(codigo="Z", activa=False)
        respuesta = self.client.get(reverse("recursos:inicio"))
        for texto in ("grupo(s) sin materias", "sin docente capacitado", "aula(s) desactivadas"):
            self.assertContains(respuesta, texto)
