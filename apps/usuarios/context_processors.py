"""Contexto disponible en todas las plantillas.

La campana del encabezado vive en `base.html`, fuera de los paneles, así que
necesita los avisos sin leer en cualquier vista y no solo en los tres paneles.
La sección del menú lateral se deriva de la ruta abierta para no marcarla desde
cada vista (y para que las subsecciones marquen su sección).
"""

from apps.notificaciones.selectors import no_leidas

# Prefijos de ruta → sección del menú lateral. El orden importa: las rutas más
# específicas van antes que las generales.
SECCIONES = (
    ("/horarios/", "horarios"),
    ("/conflictos/", "conflictos"),
    ("/usuarios/disponibilidad/", "disponibilidad"),
    ("/usuarios/lista/", "usuarios"),
    ("/usuarios/crear/", "usuarios"),
    ("/recursos/grupos/", "inscripcion"),
    ("/recursos/", "recursos"),
)


def seccion_de(ruta: str) -> str:
    """Sección del menú lateral que corresponde a la ruta (vacía si ninguna)."""
    if ruta in ("", "/"):
        return "inicio"
    for prefijo, nombre in SECCIONES:
        if ruta.startswith(prefijo):
            return nombre
    # /usuarios/<pk>/, /usuarios/<pk>/password/, /usuarios/<pk>/estado/
    resto = ruta[len("/usuarios/"):] if ruta.startswith("/usuarios/") else ""
    if resto.split("/", 1)[0].isdigit():
        return "usuarios"
    return ""


def avisos(request):
    usuario = getattr(request, "user", None)
    autenticado = usuario is not None and usuario.is_authenticated
    return {
        "no_leidas": no_leidas(usuario) if autenticado else 0,
        "seccion_actual": seccion_de(getattr(request, "path", "")),
    }
