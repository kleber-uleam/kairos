from abc import ABC, abstractmethod

from django.core.mail import send_mail


class NotificadorBase(ABC):
    """Interfaz que tu sistema espera para avisar a un usuario."""

    @abstractmethod
    def enviar(self, destinatario: str, asunto: str, mensaje: str) -> bool: ...


class DjangoMailAdapter(NotificadorBase):
    """Adapta send_mail de Django a la interfaz NotificadorBase."""

    def __init__(self, remitente: str = "no-reply@kairos.local"):
        self._remitente = remitente

    def enviar(self, destinatario, asunto, mensaje):
        enviados = send_mail(asunto, mensaje, self._remitente, [destinatario],
                             fail_silently=True)
        return enviados == 1


class ConsolaNotificador(NotificadorBase):
    """Alternativa para pruebas y demo: imprime en vez de enviar."""

    def enviar(self, destinatario, asunto, mensaje):
        print(f"[NOTIFICACIÓN] a {destinatario}: {asunto} - {mensaje}")
        return True