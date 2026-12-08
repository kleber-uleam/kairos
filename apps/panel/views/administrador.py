from django.shortcuts import render

from apps.horarios.models import Horario
from apps.horarios.presentacion import matriz
from apps.panel.presentacion import (conflictos_abiertos, resumen_administrador)
from apps.recursos.selectors import periodo_activo
from apps.usuarios.decoradores import rol_requerido

from .comun import contexto_panel


@rol_requerido("administrador")
def panel_administrador_view(request):
    periodo = request.GET.get("periodo") or periodo_activo()
    horarios = Horario.objects.all()
    if periodo:
        horarios = horarios.filter(periodo=periodo)
    horario = horarios.order_by("-creado_en").first()
    return render(request, "panel/administrador.html", contexto_panel(
        request,
        periodo=periodo,
        resumen=resumen_administrador(periodo),
        conflictos=conflictos_abiertos(periodo),
        horario=horario,
        matriz=matriz(horario.sesiones.all() if horario else []),
    ))
