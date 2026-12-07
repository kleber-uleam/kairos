from apps.usuarios.models import Usuario
from .base import EstadoCuenta

E = Usuario.Estado


class Pendiente(EstadoCuenta):
    nombre = E.PENDIENTE
    mensaje_rechazo = "Tu cuenta aún no ha sido activada"

    def transiciones_permitidas(self):
        return {E.ACTIVA, E.BLOQUEADA}


class Activa(EstadoCuenta):
    nombre = E.ACTIVA
    puede_iniciar_sesion = True

    def transiciones_permitidas(self):
        return {E.SUSPENDIDA, E.BLOQUEADA}


class Suspendida(EstadoCuenta):
    nombre = E.SUSPENDIDA
    mensaje_rechazo = "Tu cuenta está suspendida"

    def transiciones_permitidas(self):
        return {E.ACTIVA, E.BLOQUEADA}


class Bloqueada(EstadoCuenta):
    nombre = E.BLOQUEADA
    mensaje_rechazo = "Tu cuenta está bloqueada"

    def transiciones_permitidas(self):
        return {E.ACTIVA}