import logging

from django.db.models.signals import post_save
from django.dispatch import Signal, receiver

from apps.usuarios.models import Usuario

logger = logging.getLogger("usuarios")

# Señal propia: otros módulos (ej. horarios) pueden suscribirse a ella
disponibilidad_cambiada = Signal()  # args: docente, anterior, nueva


@receiver(post_save)
def registrar_creacion_usuario(sender, instance, created, **kwargs):
    if created and isinstance(instance, Usuario) and type(instance) is not Usuario:
        logger.info("Usuario creado: %s (%s)", instance.username, instance.rol)
        print(f"[LOG] Usuario creado: {instance.username} ({instance.rol})")


@receiver(disponibilidad_cambiada)
def registrar_cambio_disponibilidad(sender, docente, anterior, nueva, **kwargs):
    print(f"[LOG] {docente.username}: disponibilidad {anterior} -> {nueva}")