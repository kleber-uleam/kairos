from django.shortcuts import render

from apps.usuarios.decoradores import rol_requerido

from .comun import contexto_panel


@rol_requerido("administrador")
def panel_administrador_view(request):
    return render(request, "panel/administrador.html", contexto_panel(request))
