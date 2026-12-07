from apps.usuarios.models import Docente
from apps.usuarios.services.acceso import AccesoFacade
from apps.usuarios.services.disponibilidad import disponibilidad_de
from apps.usuarios.services.permisos import permisos_de


class AccesoMediator:
    """Coordina registro, permisos y disponibilidad sin que se conozcan entre sí."""

    def __init__(self, acceso: AccesoFacade | None = None):
        self._acceso = acceso or AccesoFacade()

    def registrar(self, rol, username, password, email="", **extra):
        cuenta = self._acceso.registrar_usuario(rol, username, password,
                                                email=email, **extra)
        return {"usuario": cuenta.usuario,
                "permisos": permisos_de(cuenta.usuario).permisos(),
                "panel": cuenta.panel}

    def cambiar_disponibilidad(self, docente: Docente, nueva: str):
        if "gestionar_disponibilidad" not in permisos_de(docente).permisos():
            raise PermissionError("El usuario no puede gestionar disponibilidad")
        disponibilidad_de(docente).cambiar_a(docente, nueva)
        return docente

    def puede_dar_clase(self, docente: Docente, dia, hora) -> bool:
        return (disponibilidad_de(docente).acepta_clases
                and docente.esta_disponible(dia, hora))