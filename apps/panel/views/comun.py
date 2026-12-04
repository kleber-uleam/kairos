from apps.notificaciones.selectors import no_leidas


def contexto_panel(request, periodo=None, **extra):
    """Contexto común de los paneles: periodo activo y avisos sin leer."""
    return {
        "periodo": periodo,
        "no_leidas": no_leidas(request.user),
        **extra,
    }
