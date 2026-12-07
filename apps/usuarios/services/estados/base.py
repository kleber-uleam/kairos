from abc import ABC, abstractmethod


class TransicionInvalida(Exception):
    """El cambio de estado no está permitido."""


class EstadoCuenta(ABC):
    """State: cada estado decide qué se puede hacer y a dónde puede pasar."""

    nombre: str = ""
    puede_iniciar_sesion: bool = False
    mensaje_rechazo: str = ""

    @abstractmethod
    def transiciones_permitidas(self) -> set[str]: ...

    def cambiar_a(self, usuario, nuevo: str, motivo: str = "", por=None):
        if nuevo not in self.transiciones_permitidas():
            raise TransicionInvalida(
                f"No se puede pasar de {self.nombre} a {nuevo}")
        anterior = usuario.estado
        usuario.estado = nuevo
        campos = ["estado"]
        if nuevo == "activa":
            # Al reactivar una cuenta se reinicia el contador de intentos fallidos
            usuario.intentos_fallidos = 0
            campos.append("intentos_fallidos")
        usuario.save(update_fields=campos)
        from apps.usuarios.models import CambioEstadoCuenta
        CambioEstadoCuenta.objects.create(usuario=usuario, anterior=anterior,
                                          nuevo=nuevo, motivo=motivo,
                                          realizado_por=por)