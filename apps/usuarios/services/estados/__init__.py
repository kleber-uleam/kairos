from apps.usuarios.models import Usuario
from .base import EstadoCuenta, TransicionInvalida
from .concretos import Activa, Bloqueada, Pendiente, Suspendida

ESTADOS = {
    Usuario.Estado.PENDIENTE: Pendiente,
    Usuario.Estado.ACTIVA: Activa,
    Usuario.Estado.SUSPENDIDA: Suspendida,
    Usuario.Estado.BLOQUEADA: Bloqueada,
}


def estado_de(usuario) -> EstadoCuenta:
    return ESTADOS[usuario.estado]()