from abc import ABC, abstractmethod
from typing import Optional

from apps.usuarios.models import Usuario


class AutenticadorBase(ABC):
    """Estrategia: cada subclase define cómo se valida una credencial."""

    @abstractmethod
    def autenticar(self, identificador: str, password: str) -> Optional[Usuario]:
        """Devuelve el Usuario si las credenciales son válidas; si no, None."""