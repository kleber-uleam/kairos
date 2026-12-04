from django.db import models


class Conflicto(models.Model):
    class Tipo(models.TextChoices):
        DOCENTE = 'docente', 'Docente'
        GRUPO = 'grupo', 'Grupo'
        AULA = 'aula', 'Aula'

    class Estado(models.TextChoices):
        PENDIENTE = 'pendiente', 'Pendiente'
        RESUELTO = 'resuelto', 'Resuelto'

    sesion_1 = models.ForeignKey('horarios.SesionClase', on_delete=models.CASCADE, related_name='conflictos_1')
    sesion_2 = models.ForeignKey('horarios.SesionClase', on_delete=models.CASCADE, related_name='conflictos_2')
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    descripcion = models.TextField()
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    fecha_deteccion = models.DateTimeField(auto_now_add=True)
    fecha_resolucion = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['sesion_1', 'sesion_2', 'tipo'], name='conflicto_par_tipo_unico'),
            models.CheckConstraint(condition=models.Q(sesion_1__lt=models.F('sesion_2')), name='conflicto_par_ordenado'),
        ]

    def __str__(self):
        return f'{self.get_tipo_display()}: {self.sesion_1} / {self.sesion_2}'
