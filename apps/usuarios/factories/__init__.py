from apps.usuarios.models import Usuario
from .administrador import AdministradorFactory
from .base import CuentaCompleta, PanelInicial, UsuarioFactory
from .docente import DocenteFactory
from .estudiante import EstudianteFactory

FACTORIES = {
    Usuario.Rol.ESTUDIANTE: EstudianteFactory,
    Usuario.Rol.DOCENTE: DocenteFactory,
    Usuario.Rol.ADMINISTRADOR: AdministradorFactory,
}


def obtener_factory(rol: str) -> UsuarioFactory:
    try:
        return FACTORIES[rol]()
    except KeyError:
        raise ValueError(f"Rol sin fábrica registrada: {rol}")