from datetime import time

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from . import services
from .patrones.exportacion import exportar_horario
from .patrones.importacion import importar_archivo
from .services import DatosSesion


class ExportacionTest(TestCase):
    def setUp(self):
        self.profe = get_user_model().objects.create_user(
            username="profe_exp", password="x12345678"
        )
        self.h = services.crear_horario(periodo="2027-1", nombre="Exp")
        services.agregar_sesion(
            self.h,
            DatosSesion(
                materia="Mate", profesor=self.profe, grupo="A1", aula="101",
                dia=1, hora_inicio=time(8, 0), hora_fin=time(10, 0),
            ),
        )

    def test_borrador_no_se_exporta(self):
        with self.assertRaises(ValidationError):
            exportar_horario(self.h, "csv")

    def test_exporta_publicado_en_cada_formato(self):
        services.publicar_horario(self.h)
        for formato in ("csv", "json", "txt"):
            contenido, estrategia = exportar_horario(self.h, formato)
            self.assertIn("Mate", contenido)
            self.assertEqual(estrategia.extension, formato)

    def test_formato_invalido(self):
        services.publicar_horario(self.h)
        with self.assertRaises(ValidationError):
            exportar_horario(self.h, "pdf")

    def test_csv_exportado_se_reimporta(self):
        services.publicar_horario(self.h)
        contenido, _ = exportar_horario(self.h, "csv")
        nuevo = importar_archivo(
            SimpleUploadedFile("reimp.csv", contenido.encode("utf-8")),
            periodo="2028-1", nombre="Reimportado CSV",
        )
        self.assertEqual(nuevo.sesiones.count(), 1)
        sesion = nuevo.sesiones.get()
        self.assertEqual(sesion.materia, "Mate")
        self.assertEqual(sesion.profesor.username, "profe_exp")
        self.assertEqual(sesion.grupo, "A1")
        self.assertEqual(sesion.aula, "101")
        self.assertEqual(sesion.dia, 1)
        self.assertEqual(sesion.hora_inicio, time(8, 0))
        self.assertEqual(sesion.hora_fin, time(10, 0))

    def test_json_exportado_se_reimporta(self):
        services.publicar_horario(self.h)
        contenido, _ = exportar_horario(self.h, "json")
        nuevo = importar_archivo(
            SimpleUploadedFile("reimp.json", contenido.encode("utf-8")),
            periodo="2028-1", nombre="Reimportado JSON",
        )
        self.assertEqual(nuevo.sesiones.count(), 1)
        self.assertEqual(nuevo.sesiones.get().profesor.username, "profe_exp")

    def test_exporta_el_username_del_docente(self):
        services.publicar_horario(self.h)
        contenido, _ = exportar_horario(self.h, "csv")
        self.assertIn("profe_exp", contenido)
        self.assertNotIn("(Docente)", contenido)
