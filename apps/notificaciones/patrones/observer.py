from abc import ABC, abstractmethod
from dataclasses import dataclass

from apps.notificaciones.models import Notificacion


@dataclass(frozen=True)
class Evento:
    """Hecho del dominio que merece avisar a uno o varios usuarios."""

    tipo: str
    titulo: str
    mensaje: str = ""
    url: str = ""
    destinatarios: tuple = ()


class Observador(ABC):
    """Interfaz mínima: un observador reacciona a un evento y cuenta filas."""

    @abstractmethod
    def actualizar(self, evento: Evento) -> int:
        ...


class Sujeto:
    """Publica eventos a sus observadores sin conocer sus implementaciones."""

    def __init__(self):
        self._observadores = []

    def suscribir(self, observador: Observador) -> None:
        if observador not in self._observadores:
            self._observadores.append(observador)

    def desuscribir(self, observador: Observador) -> None:
        if observador in self._observadores:
            self._observadores.remove(observador)

    def notificar(self, evento: Evento) -> int:
        return sum(observador.actualizar(evento)
                   for observador in tuple(self._observadores))


class ObservadorNotificacion(Observador):
    """Convierte cada evento en una fila de Notificacion por destinatario."""

    def actualizar(self, evento: Evento) -> int:
        destinatarios = self._distintos(evento.destinatarios)
        if not destinatarios:
            return 0
        Notificacion.objects.bulk_create([
            Notificacion(
                destinatario=destinatario,
                tipo=evento.tipo,
                titulo=evento.titulo,
                mensaje=evento.mensaje,
                url=evento.url,
            )
            for destinatario in destinatarios
        ])
        return len(destinatarios)

    @staticmethod
    def _distintos(destinatarios) -> list:
        vistos = set()
        distintos = []
        for destinatario in destinatarios:
            if destinatario.pk in vistos:
                continue
            vistos.add(destinatario.pk)
            distintos.append(destinatario)
        return distintos
