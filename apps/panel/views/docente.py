from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .comun import contexto_panel


@login_required
def panel_docente_view(request):
    return render(request, "panel/docente.html", contexto_panel(request))
