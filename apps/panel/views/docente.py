from django.shortcuts import render

from apps.usuarios.decoradores import rol_requerido

from .comun import contexto_panel


@rol_requerido("docente")
def panel_docente_view(request):
    return render(request, "panel/docente.html", contexto_panel(request))
