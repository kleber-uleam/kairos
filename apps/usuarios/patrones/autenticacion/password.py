from django.contrib.auth import authenticate

from apps.usuarios.models import Usuario

from .base import AutenticadorBase


class AutenticadorPassword(AutenticadorBase):
    """Estrategia de acceso: nombre de usuario o correo + contraseña."""

    def autenticar(self, identificador, password):
        username = self._username_de(identificador)
        if username is None:
            return None
        return authenticate(username=username, password=password)

    @staticmethod
    def _username_de(identificador) -> str | None:
        """Resuelve el identificador escrito a un nombre de usuario."""
        valor = (identificador or "").strip()
        if not valor:
            return None
        usuario = (Usuario.objects.filter(username=valor).first()
                   or Usuario.objects.filter(email__iexact=valor).first())
        return usuario.username if usuario is not None else None