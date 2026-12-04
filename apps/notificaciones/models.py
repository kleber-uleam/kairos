from django.conf import settings
from django.db import models


class Notificacion(models.Model):
    """Aviso dirigido a un usuario concreto."""

    class Tipo(models.TextChoices):
        HORARIO = "horario", "Horario"
        CONFLICTO = "conflicto", "Conflicto"
        DISPONIBILIDAD = "disponibilidad", "Disponibilidad"
        MATRICULA = "matricula", "Matrícula"

    destinatario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="notificaciones",
    )
    tipo = models.CharField(max_length=20, choices=Tipo.choices,
                            default=Tipo.HORARIO)
    titulo = models.CharField(max_length=160)
    mensaje = models.TextField(blank=True)
    url = models.CharField(max_length=200, blank=True)
    leida = models.BooleanField(default=False)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada_en", "-pk"]

    def marcar_leida(self):
        if not self.leida:
            self.leida = True
            self.save(update_fields=["leida"])

    def __str__(self):
        return f"{self.titulo} → {self.destinatario}"
