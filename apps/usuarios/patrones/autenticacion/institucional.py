from django.contrib.auth import authenticate

from apps.usuarios.models import Usuario
from .base import AutenticadorBase


class AutenticadorInstitucional(AutenticadorBase):
    """Estrategia 2: correo institucional + contraseña (simulado)."""

    DOMINIO = "@uleam.edu.ec"

    def autenticar(self, identificador, password):
        correo = identificador.strip().lower()
        if not correo.endswith(self.DOMINIO):
            return None
        usuario = Usuario.objects.filter(email__iexact=correo).first()
        if usuario is None:
            return None
        return authenticate(username=usuario.username, password=password)