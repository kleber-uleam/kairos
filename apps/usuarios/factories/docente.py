from apps.usuarios.models import Docente
from apps.usuarios.services.permisos.roles import PermisosDocente
from .base import PanelInicial, UsuarioFactory

class DocenteFactory(UsuarioFactory):
    def crear_usuario(self, username, password, **extra):
        return Docente.objects.create_user(username=username, password=password, **extra)

    def crear_permisos(self):
        return PermisosDocente().permisos()

    def crear_panel(self):
        return PanelInicial(titulo="Mi disponibilidad", url_name="panel_docente")