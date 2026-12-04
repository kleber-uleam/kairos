from django.shortcuts import render

from apps.horarios.facade import horarios
from apps.horarios.presentacion import matriz
from apps.panel.presentacion import resumen_docente
from apps.usuarios.decoradores import rol_requerido, usuario_actual

from .comun import contexto_panel


@rol_requerido("docente")
def panel_docente_view(request):
    docente = usuario_actual(request)
    sesiones = horarios.consultar("profesor", docente.pk)
    return render(request, "panel/docente.html", contexto_panel(
        request,
        resumen=resumen_docente(docente),
        matriz=matriz(sesiones),
        sesiones=sesiones,
        disponibilidad=docente.disponibilidades.order_by("dia", "hora_inicio"),
    ))
