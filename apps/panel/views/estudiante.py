from django.shortcuts import render

from apps.usuarios.decoradores import rol_requerido

from .comun import contexto_panel


@rol_requerido("estudiante")
def panel_estudiante_view(request):
    return render(request, "panel/estudiante.html", contexto_panel(request))
