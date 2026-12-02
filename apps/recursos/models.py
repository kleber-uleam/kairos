from django.db import models


class Recurso(models.Model):
    TIPOS = [
        ("aula", "Aula"),
        ("laboratorio", "Laboratorio"),
        ("equipo", "Equipo"),
        ("otro", "Otro"),
    ]

    nombre = models.CharField(max_length=100)
    tipo = models.CharField(max_length=20, choices=TIPOS)
    capacidad = models.PositiveIntegerField(default=1)
    ubicacion = models.CharField(max_length=150, blank=True)
    descripcion = models.TextField(blank=True)
    disponible = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nombre} ({self.get_tipo_display()})"