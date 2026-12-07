from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    """Clase base de todos los usuarios de Kairós."""

    class Rol(models.TextChoices):
        ESTUDIANTE = "estudiante", "Estudiante"
        DOCENTE = "docente", "Docente"
        ADMINISTRADOR = "administrador", "Administrador"

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        ACTIVA = "activa", "Activa"
        SUSPENDIDA = "suspendida", "Suspendida"
        BLOQUEADA = "bloqueada", "Bloqueada"

    # Cada subclase fija su rol (None = no fuerza nada)
    ROL_FIJO = None

    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.ESTUDIANTE)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    intentos_fallidos = models.PositiveSmallIntegerField(default=0)

    def save(self, *args, **kwargs):
        if self.ROL_FIJO:
            self.rol = self.ROL_FIJO
        super().save(*args, **kwargs)

    def especializado(self):
        """Devuelve la instancia hija (Docente, Estudiante...) de este usuario.
        Úsalo con request.user: request.user.especializado().permisos_del_rol()"""
        if type(self) is not Usuario:
            return self
        return getattr(self, self.rol, self)

    def permisos_del_rol(self):
        return []

    def __str__(self):
        return f"{self.username} ({self.get_rol_display()})"


class Estudiante(Usuario):
    ROL_FIJO = Usuario.Rol.ESTUDIANTE
    carrera = models.CharField(max_length=100, blank=True)
    semestre = models.PositiveSmallIntegerField(default=1)

    def permisos_del_rol(self):
        return ["ver_horario", "ver_materias"]


class Docente(Usuario):
    class Disponibilidad(models.TextChoices):
        DISPONIBLE = "disponible", "Disponible"
        NO_DISPONIBLE = "no_disponible", "No disponible"
        LICENCIA = "licencia", "En licencia"

    ROL_FIJO = Usuario.Rol.DOCENTE
    especialidad = models.CharField(max_length=100, blank=True)
    estado_disponibilidad = models.CharField(
        max_length=20, choices=Disponibilidad.choices,
        default=Disponibilidad.DISPONIBLE)

    def permisos_del_rol(self):
        return ["ver_horario", "gestionar_disponibilidad"]

    # Implementa GestionaDisponibilidad
    def agregar_disponibilidad(self, dia, inicio, fin):
        return self.disponibilidades.create(dia=dia, hora_inicio=inicio, hora_fin=fin)

    def horas_disponibles(self):
        """Total de horas declaradas en la semana y el detalle por día."""
        por_dia = {}
        for franja in self.disponibilidades.all():
            minutos = ((franja.hora_fin.hour * 60 + franja.hora_fin.minute)
                       - (franja.hora_inicio.hour * 60 + franja.hora_inicio.minute))
            por_dia[franja.dia] = por_dia.get(franja.dia, 0) + minutos / 60
        nombres = dict(DisponibilidadDocente.DIAS)
        detalle = [(nombres[dia], round(horas, 2)) for dia, horas in sorted(por_dia.items())]
        return round(sum(por_dia.values()), 2), detalle

    def esta_disponible(self, dia, hora):
        return self.disponibilidades.filter(
            dia=dia, hora_inicio__lte=hora, hora_fin__gt=hora
        ).exists()


class Administrador(Usuario):
    ROL_FIJO = Usuario.Rol.ADMINISTRADOR
    cargo = models.CharField(max_length=100, blank=True)

    def permisos_del_rol(self):
        return ["ver_horario", "gestionar_usuarios", "gestionar_recursos"]

class DisponibilidadDocente(models.Model):
    class Modalidad(models.TextChoices):
        PRESENCIAL = "presencial", "Presencial"
        VIRTUAL = "virtual", "Virtual"

    DIAS = [(1, "Lunes"), (2, "Martes"), (3, "Miércoles"),
            (4, "Jueves"), (5, "Viernes"), (6, "Sábado")]

    docente = models.ForeignKey(Docente, on_delete=models.CASCADE,
                                related_name="disponibilidades")
    dia = models.PositiveSmallIntegerField(choices=DIAS)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    modalidad = models.CharField(max_length=10, choices=Modalidad.choices,
                                 default=Modalidad.PRESENCIAL)
    def __str__(self):
        return f"{self.docente} - {self.get_dia_display()} {self.hora_inicio}-{self.hora_fin}"


class CambioEstadoCuenta(models.Model):
    """Historial: quién cambió el estado de una cuenta, cuándo y por qué."""

    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE,
                                related_name="cambios_estado")
    anterior = models.CharField(max_length=20, choices=Usuario.Estado.choices)
    nuevo = models.CharField(max_length=20, choices=Usuario.Estado.choices)
    motivo = models.CharField(max_length=200, blank=True)
    realizado_por = models.ForeignKey(Usuario, on_delete=models.SET_NULL, null=True,
                                      blank=True, related_name="+")
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-pk"]

    def __str__(self):
        return f"{self.usuario.username}: {self.anterior} -> {self.nuevo}"
