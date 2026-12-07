from apps.usuarios.models import Usuario
from .base import PermisosStrategy
from .roles import PermisosAdministrador, PermisosDocente, PermisosEstudiante

PERMISOS = {
    Usuario.Rol.ESTUDIANTE: PermisosEstudiante,
    Usuario.Rol.DOCENTE: PermisosDocente,
    Usuario.Rol.ADMINISTRADOR: PermisosAdministrador,
}


def permisos_de(usuario) -> PermisosStrategy:
    return PERMISOS[usuario.rol]()