from django.contrib.auth import authenticate

from .base import AutenticadorBase


class AutenticadorPassword(AutenticadorBase):
    """Estrategia 1: username + contraseña."""

    def autenticar(self, identificador, password):
        return authenticate(username=identificador, password=password)