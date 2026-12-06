import csv
import io
from abc import ABC, abstractmethod
from datetime import datetime

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from ..services import DatosSesion

DIAS = {
    "lunes": 1, "martes": 2, "miercoles": 3, "miércoles": 3,
    "jueves": 4, "viernes": 5, "sabado": 6, "sábado": 6,
}


class AdaptadorSesiones(ABC):
    """Convierte datos de un formato externo a una lista de DatosSesion."""

    @abstractmethod
    def adaptar(self, contenido):
        """Devuelve una lista de DatosSesion."""


class AdaptadorCSV(AdaptadorSesiones):
    """Columnas esperadas: asignatura, docente, paralelo, espacio, dia, desde, hasta.
    El docente se identifica por su username. Las horas van como HH:MM."""

    def adaptar(self, contenido):
        usuarios = get_user_model()
        sesiones = []
        lector = csv.DictReader(io.StringIO(contenido))
        for numero, fila in enumerate(lector, start=2):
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
            except (KeyError, ValueError, usuarios.DoesNotExist):
                raise ValidationError(f"Fila {numero} del CSV no es válida.")
        return sesiones