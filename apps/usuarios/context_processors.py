"""Contexto disponible en todas las plantillas.

La campana del encabezado vive en `base.html`, fuera de los paneles, así que
necesita los avisos sin leer en cualquier vista y no solo en los tres paneles.
"""

from apps.notificaciones.selectors import no_leidas


def avisos(request):
    usuario = getattr(request, "user", None)
    if usuario is None or not usuario.is_authenticated:
        return {"no_leidas": 0}
    return {"no_leidas": no_leidas(usuario)}
