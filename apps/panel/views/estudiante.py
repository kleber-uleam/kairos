from django.shortcuts import render

from apps.horarios.presentacion import matriz
from apps.horarios.selectors import por_estudiante
from apps.panel.presentacion import resumen_estudiante
from apps.recursos.selectors import grupos_de, materias_disponibles
from apps.usuarios.decoradores import rol_requerido, usuario_actual

from .comun import contexto_panel


@rol_requerido("estudiante")
def panel_estudiante_view(request):
    estudiante = usuario_actual(request)
    grupos = list(grupos_de(estudiante))
    grupo = grupos[0] if grupos else None
    sesiones = por_estudiante(estudiante)
    return render(request, "panel/estudiante.html", contexto_panel(
        request,
        resumen=resumen_estudiante(estudiante),
        grupo=grupo,
        matriz=matriz(sesiones),
        sesiones=sesiones,
        materias=grupo.materias.all() if grupo else [],
        disponibles=materias_disponibles(grupo) if grupo else [],
    ))
