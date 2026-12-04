from apps.usuarios.models import Administrador
from .base import PanelInicial, UsuarioFactory


class AdministradorFactory(UsuarioFactory):
    def crear_usuario(self, username, password, **extra):
        extra.setdefault("is_staff", True)
        return Administrador.objects.create_user(username=username, password=password, **extra)

    def crear_permisos(self):
        return Administrador().permisos_del_rol()

    def crear_panel(self):
        return PanelInicial(titulo="Administración", url_name="panel_administrador")