from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from .patrones.importacion import importar_archivo


class ImportacionTest(TestCase):
    def setUp(self):
        get_user_model().objects.create_user(
            username="profe_imp", password="x12345678"
        )

    def archivo(self, nombre, texto):
        return SimpleUploadedFile(nombre, texto.encode("utf-8"))

    def test_importa_csv(self):
        texto = (
            "asignatura,docente,paralelo,espacio,dia,desde,hasta\n"
            "Redes,profe_imp,C1,101,martes,08:00,10:00\n"
        )
        h = importar_archivo(
            self.archivo("h.csv", texto), periodo="2027-1", nombre="Imp CSV"
        )
        self.assertEqual(h.sesiones.count(), 1)

    def test_importa_json(self):
        texto = (
            '[{"asignatura": "Redes", "docente": "profe_imp", "paralelo": "C1",'
            ' "espacio": "101", "dia": "martes", "desde": "08:00",'
            ' "hasta": "10:00"}]'
        )
        h = importar_archivo(
            self.archivo("h.json", texto), periodo="2027-1", nombre="Imp JSON"
        )
        self.assertEqual(h.sesiones.count(), 1)

    def test_formato_no_soportado(self):
        with self.assertRaises(ValidationError):
            importar_archivo(
                self.archivo("h.xlsx", "x"), periodo="2027-1", nombre="X"
            )

    def test_archivo_vacio_se_rechaza(self):
        with self.assertRaises(ValidationError):
            importar_archivo(
                self.archivo("h.csv", "asignatura,docente,paralelo,espacio,dia,desde,hasta\n"),
                periodo="2027-1", nombre="Vacio",
            )