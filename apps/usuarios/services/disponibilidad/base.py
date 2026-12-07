from abc import ABC, abstractmethod


class CambioDisponibilidadInvalido(Exception):
    """El cambio de disponibilidad no está permitido."""


class EstadoDisponibilidad(ABC):
    nombre: str = ""
    acepta_clases: bool = False

    @abstractmethod
    def transiciones_permitidas(self) -> set[str]: ...

    def cambiar_a(self, docente, nuevo: str):
        if nuevo not in self.transiciones_permitidas():
            raise CambioDisponibilidadInvalido(
                f"No se puede pasar de {self.nombre} a {nuevo}")
        anterior = docente.estado_disponibilidad
        docente.estado_disponibilidad = nuevo
        docente.save(update_fields=["estado_disponibilidad"])
        from apps.usuarios.signals import disponibilidad_cambiada
        disponibilidad_cambiada.send(sender=type(docente), docente=docente,
                                     anterior=anterior, nueva=nuevo)