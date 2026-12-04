from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from .models import Conflicto
from .services import conflictos


@admin.register(Conflicto)
class ConflictoAdmin(admin.ModelAdmin):
    list_display = ('tipo', 'sesion_1', 'sesion_2', 'estado', 'fecha_deteccion')
    list_filter = ('tipo', 'estado', 'sesion_1__horario__periodo')
    readonly_fields = ('sesion_1', 'sesion_2', 'tipo', 'descripcion', 'estado', 'fecha_deteccion', 'fecha_resolucion')
    actions = ['confirmar_resolucion']

    def has_add_permission(self, request):
        return False

    @admin.action(description='Confirmar resolución de conflictos')
    def confirmar_resolucion(self, request, queryset):
        for conflicto in queryset:
            try:
                conflictos.resolver(conflicto)
                self.message_user(request, f'Conflicto {conflicto.pk} resuelto.')
            except ValidationError as error:
                self.message_user(request, '; '.join(error.messages), messages.ERROR)
