from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .comun import contexto_panel


@login_required
def panel_estudiante_view(request):
    return render(request, "panel/estudiante.html", contexto_panel(request))
