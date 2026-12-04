from abc import ABC, abstractmethod
from dataclasses import dataclass

from apps.usuarios.models import Usuario


@dataclass(frozen=True)
class PanelInicial:
    """Producto: a dónde llega el usuario al iniciar sesión."""
    titulo: str
    url_name: str


@dataclass
class CuentaCompleta:
    """La familia de productos que entrega cada fábrica."""
    usuario: Usuario
    permisos: list[str]
    panel: PanelInicial


class UsuarioFactory(ABC):
    """Fábrica abstracta: cada rol implementa sus tres productos."""

    @abstractmethod
    def crear_usuario(self, username: str, password: str, **extra) -> Usuario: ...

    @abstractmethod
    def crear_permisos(self) -> list[str]: ...

    @abstractmethod
    def crear_panel(self) -> PanelInicial: ...

    def crear_cuenta(self, username: str, password: str, **extra) -> CuentaCompleta:
        return CuentaCompleta(
            usuario=self.crear_usuario(username, password, **extra),
            permisos=self.crear_permisos(),
            panel=self.crear_panel(),
        )