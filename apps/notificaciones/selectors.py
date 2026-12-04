from .models import Notificacion


def bandeja(usuario):
    """Notificaciones del usuario, de la más reciente a la más antigua."""
    return Notificacion.objects.filter(destinatario=usuario)


def no_leidas(usuario) -> int:
    return bandeja(usuario).filter(leida=False).count()
