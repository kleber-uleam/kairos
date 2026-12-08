from apps.notificaciones.selectors import no_leidas
from apps.recursos.selectors import periodo_activo


def contexto_panel(request, periodo=None, **extra):
    """Contexto común de los paneles: periodo vigente y avisos sin leer.

    `periodo` es el filtro elegido en la vista; si no hay, la barra superior
    muestra el periodo activo real en lugar de «Sin periodo activo».
    """
    return {
        "periodo": periodo or periodo_activo(),
        "no_leidas": no_leidas(request.user),
        **extra,
    }
