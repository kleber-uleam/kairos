"""Quién puede abrir un horario según su rol y el estado del horario.

Regla del sistema: un horario publicado lo consulta cualquier usuario con
sesión; un borrador solo lo ven la administración y el docente titular (quien
dicta al menos una de sus sesiones).
"""

from django.db.models import Q

from apps.usuarios.models import Usuario

from .models import Horario


def _perfil(usuario):
    return usuario.especializado()


def es_administrador(usuario) -> bool:
    return _perfil(usuario).rol == Usuario.Rol.ADMINISTRADOR


def es_titular(usuario, horario) -> bool:
    """Docente que dicta al menos una sesión del horario."""
    perfil = _perfil(usuario)
    if perfil.rol != Usuario.Rol.DOCENTE:
        return False
    return horario.sesiones.filter(profesor=perfil).exists()


def puede_ver(usuario, horario) -> bool:
    if horario.estado == Horario.Estado.PUBLICADO:
        return True
    return es_administrador(usuario) or es_titular(usuario, horario)


def visibles(usuario, consulta):
    """Filtra un queryset de Horario a los que el usuario puede abrir."""
    if es_administrador(usuario):
        return consulta
    publicados = Q(estado=Horario.Estado.PUBLICADO)
    perfil = _perfil(usuario)
    if perfil.rol == Usuario.Rol.DOCENTE:
        publicados |= Q(sesiones__profesor=perfil)
    return consulta.filter(publicados).distinct()
