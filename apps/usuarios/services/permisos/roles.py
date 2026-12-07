from .base import PermisosStrategy


class PermisosEstudiante(PermisosStrategy):
    def permisos(self):
        return ["ver_horario", "ver_materias"]


class PermisosDocente(PermisosStrategy):
    def permisos(self):
        return ["ver_horario", "gestionar_disponibilidad"]


class PermisosAdministrador(PermisosStrategy):
    def permisos(self):
        return ["ver_horario", "gestionar_usuarios", "gestionar_recursos"]