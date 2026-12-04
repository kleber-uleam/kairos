from apps.usuarios.models import Estudiante
from .base import PanelInicial, UsuarioFactory


class EstudianteFactory(UsuarioFactory):
    def crear_usuario(self, username, password, **extra):
        return Estudiante.objects.create_user(username=username, password=password, **extra)

    def crear_permisos(self):
        return Estudiante().permisos_del_rol()

    def crear_panel(self):
        return PanelInicial(titulo="Mi horario", url_name="panel_estudiante")