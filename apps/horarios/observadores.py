import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class ObservadorHorario(ABC):
    """Contrato: reacciona cuando un horario cambia."""

    @abstractmethod
    def actualizar(self, evento, horario):
        """Recibe el nombre del evento y el horario afectado."""


class RegistroEventos(ObservadorHorario):
    """Guarda en el log cada evento del horario."""

    def actualizar(self, evento, horario):
        logger.info("Evento '%s' en el horario %s (%s)",
                    evento, horario.pk, horario)


class ContadorEventos(ObservadorHorario):
    """Cuenta cuántas veces ocurrió cada evento (útil para pruebas)."""

    def __init__(self):
        self.conteo = {}

    def actualizar(self, evento, horario):
        self.conteo[evento] = self.conteo.get(evento, 0) + 1


class SujetoHorario:
    """Mantiene la lista de observadores y los notifica (patrón Observer)."""

    def __init__(self):
        self._observadores = []

    def suscribir(self, observador):
        if observador not in self._observadores:
            self._observadores.append(observador)

    def desuscribir(self, observador):
        if observador in self._observadores:
            self._observadores.remove(observador)

    def notificar(self, evento, horario):
        for observador in list(self._observadores):
            observador.actualizar(evento, horario)


# Sujeto compartido: otros módulos pueden suscribirse a él.
eventos_horario = SujetoHorario()
eventos_horario.suscribir(RegistroEventos())