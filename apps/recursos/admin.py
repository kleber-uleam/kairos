from django.contrib import admin

from .models import AulaLaboratorio, AulaTeorica, GrupoEstudiante, Materia


@admin.register(Materia)
class MateriaAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "semestre", "horas_semanales", "modalidad", "activa")
    list_filter = ("semestre", "modalidad", "activa")
    search_fields = ("codigo", "nombre")


@admin.register(AulaTeorica)
class AulaTeoricaAdmin(admin.ModelAdmin):
    list_display = ("codigo", "edificio", "capacidad", "tiene_proyector", "activa")
    search_fields = ("codigo", "nombre")


@admin.register(AulaLaboratorio)
class AulaLaboratorioAdmin(admin.ModelAdmin):
    list_display = ("codigo", "edificio", "capacidad", "numero_equipos", "especialidad", "activa")
    search_fields = ("codigo", "nombre", "especialidad")


@admin.register(GrupoEstudiante)
class GrupoEstudianteAdmin(admin.ModelAdmin):
    list_display = ("codigo", "periodo", "jornada", "cupo")
    list_filter = ("periodo", "semestre", "jornada")
    # La matrícula se hace desde /recursos/ para que se apliquen las reglas.
    exclude = ("estudiantes", "materias")
