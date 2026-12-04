"""Patrón State: el ciclo de vida del horario como objetos con reglas propias."""

from abc import ABC, abstractmethod


class EstadoHorario(ABC):
    """Contrato: cada estado responde qué permite hacer y a dónde puede ir."""

    nombre = ""

    @abstractmethod
    def puede_editar(self) -> bool:
        """¿Se pueden agregar, quitar o mover sesiones?"""

    @abstractmethod
    def puede_publicar(self) -> bool:
        """¿Se puede pasar a publicado?"""

    @abstractmethod
    def transiciones(self) -> tuple:
        """Estados alcanzables desde este."""


class Borrador(EstadoHorario):
    nombre = "borrador"

    def puede_editar(self):
        return True

    def puede_publicar(self):
        return True

    def transiciones(self):
        return ("en_revision", "publicado", "archivado")


class EnRevision(EstadoHorario):
    nombre = "en_revision"

    def puede_editar(self):
        return True

    def puede_publicar(self):
        return True

    def transiciones(self):
        return ("borrador", "publicado", "archivado")


class Publicado(EstadoHorario):
    nombre = "publicado"

    def puede_editar(self):
        return False

    def puede_publicar(self):
        return False

    def transiciones(self):
        return ("archivado",)


class Archivado(EstadoHorario):
    nombre = "archivado"

    def puede_editar(self):
        return False

    def puede_publicar(self):
        return False

    def transiciones(self):
        return ()


ESTADOS = {estado.nombre: estado()
           for estado in (Borrador, EnRevision, Publicado, Archivado)}


def estado_de(horario) -> EstadoHorario:
    """Estado del horario; un valor desconocido se trata como borrador."""
    return ESTADOS.get(horario.estado, ESTADOS[Borrador.nombre])
