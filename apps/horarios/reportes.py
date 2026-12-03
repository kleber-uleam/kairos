import csv
import io
from abc import ABC, abstractmethod

from . import composite


# --- Implementación: cómo se entrega ---

class FormatoSalida(ABC):
    @abstractmethod
    def render(self, titulo, filas):
        """Convierte una lista de filas (listas) en texto."""


class FormatoTexto(FormatoSalida):
    def render(self, titulo, filas):
        lineas = [titulo, "-" * len(titulo)]
        lineas += [" | ".join(str(c) for c in fila) for fila in filas]
        return "\n".join(lineas)


class FormatoCSV(FormatoSalida):
    def render(self, titulo, filas):
        salida = io.StringIO()
        escritor = csv.writer(salida)
        escritor.writerows(filas)
        return salida.getvalue()


# --- Abstracción: qué reporte es ---

class Reporte(ABC):
    def __init__(self, formato: FormatoSalida):
        self._formato = formato  # el "puente"

    @abstractmethod
    def generar(self, horario):
        """Devuelve el reporte ya formateado."""


class ReporteResumen(Reporte):
    def generar(self, horario):
        filas = [["Dia", "Horas"]]
        for dia, horas in composite.horas_por_dia(horario).items():
            filas.append([dia, horas])
        filas.append(["Total", composite.horas_totales(horario)])
        return self._formato.render(f"Resumen de {horario.nombre}", filas)


class ReporteDetalle(Reporte):
    def generar(self, horario):
        filas = [["Materia", "Profesor", "Grupo", "Aula", "Dia", "Inicio", "Fin"]]
        for s in horario.sesiones.all():
            filas.append([
                s.materia, s.profesor, s.grupo, s.aula,
                s.get_dia_display(),
                s.hora_inicio.strftime("%H:%M"), s.hora_fin.strftime("%H:%M"),
            ])
        return self._formato.render(f"Detalle de {horario.nombre}", filas)


REPORTES = {"resumen": ReporteResumen, "detalle": ReporteDetalle}
FORMATOS = {"texto": FormatoTexto, "csv": FormatoCSV}


def generar_reporte(horario, tipo, formato):
    if tipo not in REPORTES or formato not in FORMATOS:
        raise ValueError("Tipo o formato de reporte no válido.")
    return REPORTES[tipo](FORMATOS[formato]()).generar(horario)