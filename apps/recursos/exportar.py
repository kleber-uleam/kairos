"""Exportación de los reportes a CSV.

Cada reporte define sus columnas como (encabezado, función que saca el valor
de una fila). Así agregar un reporte nuevo no obliga a tocar la vista.
"""
import csv

from django.http import HttpResponse

COLUMNAS = {
    "aulas": [
        ("Código", lambda f: f.aula.codigo),
        ("Descripción", lambda f: f.descripcion),
        ("Capacidad efectiva", lambda f: f.capacidad_efectiva),
        ("Sesiones por semana", lambda f: f.sesiones),
        ("Horas ocupadas", lambda f: f.horas_ocupadas),
        ("Ocupación % de la semana", lambda f: f.ocupacion),
        ("Activa", lambda f: "Sí" if f.aula.activa else "No"),
    ],
    "materias": [
        ("Código", lambda f: f.materia.codigo),
        ("Materia", lambda f: f.materia.nombre),
        ("Semestre", lambda f: f.materia.semestre),
        ("Docentes capacitados", lambda f: f.docentes),
        ("Grupos", lambda f: f.grupos_inscritos),
        ("Horas requeridas", lambda f: f.horas_requeridas),
        ("Horas programadas", lambda f: f.horas_programadas),
        ("Cumplimiento", lambda f: f.estado),
    ],
    "grupos": [
        ("Grupo", lambda f: f.grupo.codigo),
        ("Periodo", lambda f: f.grupo.periodo),
        ("Jornada", lambda f: f.grupo.get_jornada_display()),
        ("Estudiantes", lambda f: f.estudiantes),
        ("Cupo", lambda f: f.grupo.cupo),
        ("Ocupación %", lambda f: f.ocupacion),
        ("Materias", lambda f: f.materias),
        ("Horas requeridas", lambda f: f.horas_requeridas),
        ("Horas programadas", lambda f: f.horas_programadas),
    ],
    "matricula": [
        ("Grupo", lambda f: f.grupo.codigo),
        ("Periodo", lambda f: f.grupo.periodo),
        ("Usuario", lambda f: f.estudiante.username),
        ("Apellidos", lambda f: f.estudiante.last_name),
        ("Nombres", lambda f: f.estudiante.first_name),
        ("Correo", lambda f: f.estudiante.email),
        ("Carrera", lambda f: f.estudiante.carrera),
    ],
}


def reporte_csv(tipo, filas):
    columnas = COLUMNAS[tipo]
    respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
    respuesta["Content-Disposition"] = f'attachment; filename="reporte_{tipo}.csv"'
    respuesta.write("﻿")  # BOM: Excel reconoce las tildes
    escritor = csv.writer(respuesta)
    escritor.writerow([encabezado for encabezado, _ in columnas])
    for fila in filas:
        escritor.writerow([valor(fila) for _, valor in columnas])
    return respuesta
