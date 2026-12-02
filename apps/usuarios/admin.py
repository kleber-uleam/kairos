from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (Administrador, DisponibilidadDocente, Docente,
                     Estudiante, Usuario)


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Kairós", {"fields": ("rol", "estado")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Kairós", {"fields": ("rol", "estado")}),)
    list_display = ("username", "email", "rol", "estado", "is_staff")
    list_filter = ("rol", "estado")


admin.site.register(Estudiante, UserAdmin)
admin.site.register(Docente, UserAdmin)
admin.site.register(Administrador, UserAdmin)
admin.site.register(DisponibilidadDocente)