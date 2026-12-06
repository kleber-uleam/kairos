from .patrones.observer import Evento, ObservadorNotificacion, Sujeto

# Bus de eventos de la aplicación, ya conectado a la bandeja de notificaciones.
bus = Sujeto()
bus.suscribir(ObservadorNotificacion())


def publicar(evento: Evento) -> int:
    """Publica un evento y devuelve cuántas notificaciones se crearon."""
    return bus.notificar(evento)
