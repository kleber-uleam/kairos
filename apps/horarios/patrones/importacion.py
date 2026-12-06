import json
from abc import ABC, abstractmethod
from datetime import datetime

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from .. import services
from ..services import DatosSesion
from .adaptador_sesiones import DIAS, AdaptadorCSV


class ImportadorHorario(ABC):
    """Patrón Template Method: define el esqueleto de la importación."""

    def importar(self, archivo, *, periodo, nombre, modalidad="presencial"):
        contenido = self.leer(archivo)          # paso 1 (común)
        sesiones = self.convertir(contenido)    # paso 2 (cambia por formato)
        self.validar(sesiones)                  # paso 3 (gancho opcional)
        return services.crear_horario_completo(  # paso 4 (común)
            periodo=periodo, nombre=nombre,
            sesiones=sesiones, modalidad=modalidad,
        )

    def leer(self, archivo):
        try:
            return archivo.read().decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValidationError("El archivo debe estar en UTF-8.")

    @abstractmethod
    def convertir(self, contenido):
        """Devuelve una lista de DatosSesion."""

    def validar(self, sesiones):
        if not sesiones:
            raise ValidationError("El archivo no contiene sesiones.")


class ImportadorCSV(ImportadorHorario):
    def convertir(self, contenido):
        return AdaptadorCSV().adaptar(contenido)


class ImportadorJSON(ImportadorHorario):
    """Lista de objetos con: asignatura, docente, paralelo, espacio,
    dia, desde, hasta."""

    def convertir(self, contenido):
        usuarios = get_user_model()
        try:
            filas = json.loads(contenido)
        except json.JSONDecodeError:
            raise ValidationError("El JSON no es válido.")
        if not isinstance(filas, list):
            raise ValidationError("El JSON debe ser una lista de sesiones.")
        sesiones = []
        for numero, fila in enumerate(filas, start=1):
            try:
                sesiones.append(
                    DatosSesion(
                        materia=fila["asignatura"].strip(),
                        profesor=usuarios.objects.get(
                            username=fila["docente"].strip()
                        ),
                        grupo=fila["paralelo"].strip(),
                        aula=fila["espacio"].strip(),
                        dia=DIAS[fila["dia"].strip().lower()],
                        hora_inicio=datetime.strptime(
                            fila["desde"].strip(), "%H:%M"
                        ).time(),
                        hora_fin=datetime.strptime(
                            fila["hasta"].strip(), "%H:%M"
                        ).time(),
                    )
                )
            except (KeyError, ValueError, TypeError, AttributeError,
                    usuarios.DoesNotExist):
                raise ValidationError(f"Elemento {numero} del JSON no es válido.")
        return sesiones


IMPORTADORES = {".csv": ImportadorCSV, ".json": ImportadorJSON}


def importar_archivo(archivo, *, periodo, nombre, modalidad="presencial"):
    nombre_archivo = archivo.name.lower()
    for extension, clase in IMPORTADORES.items():
        if nombre_archivo.endswith(extension):
            return clase().importar(
                archivo, periodo=periodo, nombre=nombre, modalidad=modalidad
            )
    raise ValidationError("Formato no soportado. Usa un archivo .csv o .json.")