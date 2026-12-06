import csv
import io
import json
from abc import ABC, abstractmethod

from django.core.exceptions import ValidationError

from ..models import Horario


def _filas(horario):
    return [
        {
            "materia": s.materia,
            "profesor": str(s.profesor),
            "grupo": s.grupo,
            "aula": s.aula,
            "dia": s.get_dia_display(),
            "inicio": s.hora_inicio.strftime("%H:%M"),
            "fin": s.hora_fin.strftime("%H:%M"),
        }
        for s in horario.sesiones.all()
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
        campos = ["materia", "profesor", "grupo", "aula", "dia", "inicio", "fin"]
        escritor = csv.DictWriter(salida, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(_filas(horario))
        return salida.getvalue()


class ExportarJSON(EstrategiaExportacion):
    extension = "json"
    content_type = "application/json"

    def exportar(self, horario):
        datos = {
            "nombre": horario.nombre,
            "periodo": horario.periodo,
            "sesiones": _filas(horario),
        }
        return json.dumps(datos, ensure_ascii=False, indent=2)


class ExportarTexto(EstrategiaExportacion):
    extension = "txt"
    content_type = "text/plain"

    def exportar(self, horario):
        lineas = [f"{horario.nombre} ({horario.periodo})", ""]
        for f in _filas(horario):
            lineas.append(
                f"{f['dia']} {f['inicio']}-{f['fin']} | {f['materia']} | "
                f"{f['profesor']} | {f['grupo']} | {f['aula']}"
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