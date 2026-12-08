from django.contrib import admin

from .models import AulaLaboratorio, AulaTeorica, GrupoEstudiante, Materia


@admin.action(description="Activar seleccionados")
def activar(modeladmin, request, queryset):
    total = queryset.update(activa=True)
    modeladmin.message_user(request, f"{total} registro(s) activados.")


@admin.action(description="Desactivar seleccionados")
def desactivar(modeladmin, request, queryset):
    total = queryset.update(activa=False)
    modeladmin.message_user(request, f"{total} registro(s) desactivados.")


@admin.register(Materia)
class MateriaAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "semestre", "horas_semanales", "modalidad", "activa")
    list_filter = ("semestre", "modalidad", "activa")
    search_fields = ("codigo", "nombre")
    filter_horizontal = ("docentes", "prerrequisitos")
    actions = [activar, desactivar]


class AulaAdminBase(admin.ModelAdmin):
    list_filter = ("activa", "edificio")
    actions = [activar, desactivar]


@admin.register(AulaTeorica)
class AulaTeoricaAdmin(AulaAdminBase):
    list_display = ("codigo", "edificio", "capacidad", "tiene_proyector", "activa")
    search_fields = ("codigo", "nombre")


@admin.register(AulaLaboratorio)
class AulaLaboratorioAdmin(AulaAdminBase):
    list_display = ("codigo", "edificio", "capacidad", "numero_equipos", "especialidad", "activa")
    search_fields = ("codigo", "nombre", "especialidad")


@admin.register(GrupoEstudiante)
class GrupoEstudianteAdmin(admin.ModelAdmin):
    list_display = ("codigo", "periodo", "jornada", "cupo", "inscritos")
    list_filter = ("periodo", "semestre", "jornada")
    # La matrícula se hace desde /recursos/ para que se apliquen las reglas.
    exclude = ("estudiantes", "materias")

    @admin.display(description="Inscritos")
    def inscritos(self, grupo):
        return grupo.numero_estudiantes()
