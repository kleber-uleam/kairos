from apps.usuarios.factories import obtener_factory


def panel_de(usuario) -> str:
    """Nombre de URL del panel que corresponde al rol del usuario."""
    return obtener_factory(usuario.rol).crear_panel().url_name
