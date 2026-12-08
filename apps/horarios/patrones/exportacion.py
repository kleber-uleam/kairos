import csv
import io
import json
from abc import ABC, abstractmethod

from django.core.exceptions import ValidationError

from ..models import Horario


# Claves canónicas compartidas con los importadores CSV/JSON, de modo que
# un archivo exportado se pueda volver a importar sin retocarlo.
CAMPOS = ["asignatura", "docente", "paralelo", "espacio", "dia", "desde", "hasta"]


def _filas(horario):
    return [
        {
            "asignatura": s.materia,
            "docente": s.profesor.username,
            "paralelo": s.grupo,
            "espacio": s.aula,
            "dia": s.get_dia_display(),
            "desde": s.hora_inicio.strftime("%H:%M"),
            "hasta": s.hora_fin.strftime("%H:%M"),
        }
        for s in horario.sesiones.select_related("profesor")
    ]


class EstrategiaExportacion(ABC):
    """Patrón Strategy: cada formato es una estrategia intercambiable."""

    extension = ""
    content_type = "text/plain"

    @abstractmethod
    def exportar(self, horario):
        """Devuelve el horario como texto en este formato."""


class ExportarCSV(EstrategiaExportacion):
    extension = "csv"
    content_type = "text/csv"

    def exportar(self, horario):
        salida = io.StringIO()
        escritor = csv.DictWriter(salida, fieldnames=CAMPOS)
        escritor.writeheader()
        escritor.writerows(_filas(horario))
        return salida.getvalue()


class ExportarJSON(EstrategiaExportacion):
    extension = "json"
    content_type = "application/json"

    def exportar(self, horario):
        # Lista de sesiones: mismo contrato que ImportadorJSON.
        return json.dumps(_filas(horario), ensure_ascii=False, indent=2)


class ExportarTexto(EstrategiaExportacion):
    extension = "txt"
    content_type = "text/plain"

    def exportar(self, horario):
        lineas = [f"{horario.nombre} ({horario.periodo})", ""]
        for f in _filas(horario):
            lineas.append(
                f"{f['dia']} {f['desde']}-{f['hasta']} | {f['asignatura']} | "
                f"{f['docente']} | {f['paralelo']} | {f['espacio']}"
            )
        return "\n".join(lineas)


ESTRATEGIAS = {
    "csv": ExportarCSV,
    "json": ExportarJSON,
    "txt": ExportarTexto,
}


def obtener_estrategia(formato):
    try:
        return ESTRATEGIAS[formato]()
    except KeyError:
        raise ValidationError(f"Formato de exportación no válido: {formato}")


def exportar_horario(horario, formato):
    """Devuelve (contenido, estrategia). Solo horarios publicados."""
    if horario.estado != Horario.Estado.PUBLICADO:
        raise ValidationError("Solo se pueden exportar horarios publicados.")
    estrategia = obtener_estrategia(formato)
    return estrategia.exportar(horario), estrategia