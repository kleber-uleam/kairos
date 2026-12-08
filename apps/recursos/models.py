from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.usuarios.models import Docente, Estudiante


def normalizar_codigo(codigo):
    """'  poo 301 ' -> 'POO-301': sin espacios sobrantes y en mayúsculas."""
    return "-".join(codigo.split()).upper()


class TipoAula(models.TextChoices):
    """Tipos de aula del sistema (enumeración)."""
    TEORICA = "teorica", "Teórica"
    LABORATORIO = "laboratorio", "Laboratorio"


class Modalidad(models.TextChoices):
    PRESENCIAL = "presencial", "Presencial"
    VIRTUAL = "virtual", "Virtual"


class Jornada(models.TextChoices):
    MATUTINA = "matutina", "Matutina"
    VESPERTINA = "vespertina", "Vespertina"


# --------------------------------------------------------------------------
# Materia
# --------------------------------------------------------------------------

class Materia(models.Model):
    codigo = models.CharField("código", max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    semestre = models.PositiveSmallIntegerField(default=1)
    horas_semanales = models.PositiveSmallIntegerField(default=4)
    modalidad = models.CharField(
        max_length=10, choices=Modalidad.choices, default=Modalidad.PRESENCIAL
    )
    tipo_aula = models.CharField(
        "tipo de aula requerida", max_length=15,
        choices=TipoAula.choices, default=TipoAula.TEORICA,
        help_text="Se ignora en materias virtuales.",
    )
    activa = models.BooleanField(default=True)
    docentes = models.ManyToManyField(
        Docente, related_name="materias_capacitado", blank=True,
        verbose_name="docentes capacitados",
        help_text="Profesores que pueden dictar esta materia.",
    )
    prerrequisitos = models.ManyToManyField(
        "self", symmetrical=False, related_name="habilita", blank=True,
        help_text="Materias que se deben aprobar antes.",
    )

    class Meta:
        ordering = ["semestre", "nombre"]

    def save(self, *args, **kwargs):
        self.codigo = normalizar_codigo(self.codigo)
        super().save(*args, **kwargs)

    def todos_los_prerrequisitos(self):
        """Prerrequisitos directos e indirectos (recorrido del grafo)."""
        vistos, pendientes = set(), list(self.prerrequisitos.all())
        while pendientes:
            materia = pendientes.pop()
            if materia.pk in vistos:
                continue
            vistos.add(materia.pk)
            pendientes.extend(materia.prerrequisitos.all())
        return Materia.objects.filter(pk__in=vistos)

    def validar_prerrequisitos(self, candidatas):
        """Evita ciclos: una materia no puede depender de sí misma."""
        for candidata in candidatas:
            if candidata.pk == self.pk:
                raise ValidationError("Una materia no puede ser prerrequisito de sí misma.")
            if self.pk and candidata.todos_los_prerrequisitos().filter(pk=self.pk).exists():
                raise ValidationError(
                    f"{candidata.codigo} ya depende de {self.codigo}: se formaría un ciclo.")
            if candidata.semestre >= self.semestre:
                raise ValidationError(
                    f"{candidata.codigo} es de semestre {candidata.semestre}; "
                    f"un prerrequisito debe ser de un semestre anterior.")

    def puede_dictarla(self, docente):
        """¿El docente está capacitado para esta materia?"""
        return self.docentes.filter(pk=docente.pk).exists()

    def requiere_aula(self):
        """Las materias virtuales no necesitan aula física."""
        return self.modalidad == Modalidad.PRESENCIAL

    def clean(self):
        if self.semestre < 1:
            raise ValidationError({"semestre": "El semestre debe ser mayor a 0."})
        if self.horas_semanales < 1:
            raise ValidationError(
                {"horas_semanales": "La materia necesita al menos 1 hora semanal."}
            )
        if self.modalidad == Modalidad.VIRTUAL and self.tipo_aula == TipoAula.LABORATORIO:
            raise ValidationError({"tipo_aula": (
                "Una materia virtual no usa aula física; si necesita laboratorio "
                "debe ser presencial.")})

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"


# --------------------------------------------------------------------------
# Aulas: clase base + especializaciones (herencia y polimorfismo)
# --------------------------------------------------------------------------

class Aula(models.Model):
    """Clase base de todos los espacios físicos."""

    # Cada subclase fija su tipo (mismo criterio que Usuario.ROL_FIJO)
    TIPO_FIJO = None

    codigo = models.CharField("código", max_length=20, unique=True)
    nombre = models.CharField(max_length=100, blank=True)
    edificio = models.CharField(max_length=50, blank=True)
    capacidad = models.PositiveSmallIntegerField(default=30)
    tipo = models.CharField(
        max_length=15, choices=TipoAula.choices, default=TipoAula.TEORICA
    )
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["codigo"]

    def save(self, *args, **kwargs):
        self.codigo = normalizar_codigo(self.codigo)
        if self.TIPO_FIJO:
            self.tipo = self.TIPO_FIJO
        super().save(*args, **kwargs)

    def especializado(self):
        """Devuelve la instancia hija (AulaTeorica o AulaLaboratorio)."""
        if type(self) is not Aula:
            return self
        relacion = {
            TipoAula.TEORICA: "aulateorica",
            TipoAula.LABORATORIO: "aulalaboratorio",
        }.get(self.tipo)
        return getattr(self, relacion, self) if relacion else self

    def clean(self):
        if self.capacidad < 1:
            raise ValidationError({"capacidad": "El aula debe tener al menos 1 puesto."})

    # --- Métodos que cada subclase puede redefinir (polimorfismo) ---

    def capacidad_efectiva(self):
        """Cuántos estudiantes caben realmente."""
        return self.capacidad

    def admite(self, materia):
        """¿Se puede dictar esta materia en el aula?"""
        return materia.requiere_aula() and materia.tipo_aula == self.tipo

    def puede_recibir(self, grupo):
        return grupo.numero_estudiantes() <= self.capacidad_efectiva()

    def describir(self):
        return f"Aula {self.codigo} ({self.capacidad} puestos)"

    def __str__(self):
        return self.codigo


class AulaTeorica(Aula):
    TIPO_FIJO = TipoAula.TEORICA
    tiene_proyector = models.BooleanField(default=True)

    class Meta:
        verbose_name = "aula teórica"
        verbose_name_plural = "aulas teóricas"

    def describir(self):
        extra = "con proyector" if self.tiene_proyector else "sin proyector"
        return f"Aula teórica {self.codigo} ({self.capacidad} puestos, {extra})"


class AulaLaboratorio(Aula):
    TIPO_FIJO = TipoAula.LABORATORIO
    numero_equipos = models.PositiveSmallIntegerField("número de equipos", default=20)
    especialidad = models.CharField(max_length=100, blank=True)

    class Meta:
        verbose_name = "aula de laboratorio"
        verbose_name_plural = "aulas de laboratorio"

    def clean(self):
        super().clean()
        if self.numero_equipos < 1:
            raise ValidationError(
                {"numero_equipos": "Un laboratorio necesita al menos 1 equipo."})

    def capacidad_efectiva(self):
        # En un laboratorio el límite real es el número de equipos.
        return min(self.capacidad, self.numero_equipos)

    def describir(self):
        especialidad = f" de {self.especialidad}" if self.especialidad else ""
        return (f"Laboratorio{especialidad} {self.codigo} "
                f"({self.numero_equipos} equipos)")


# --------------------------------------------------------------------------
# Grupo de estudiantes (paralelo) + matrícula
# --------------------------------------------------------------------------

class GrupoEstudiante(models.Model):
    """Paralelo de un semestre en un periodo. Implementa GestionaMatricula."""

    periodo = models.CharField(max_length=20)
    semestre = models.PositiveSmallIntegerField(default=1)
    paralelo = models.CharField(max_length=5)
    jornada = models.CharField(
        max_length=10, choices=Jornada.choices, default=Jornada.MATUTINA
    )
    cupo = models.PositiveSmallIntegerField(default=35)
    estudiantes = models.ManyToManyField(
        Estudiante, related_name="grupos", blank=True
    )
    materias = models.ManyToManyField(Materia, related_name="grupos", blank=True)

    class Meta:
        ordering = ["periodo", "semestre", "paralelo"]
        constraints = [
            models.UniqueConstraint(
                fields=["periodo", "semestre", "paralelo"],
                name="grupo_periodo_semestre_paralelo_unico",
            )
        ]

    def save(self, *args, **kwargs):
        self.paralelo = self.paralelo.strip().upper()
        super().save(*args, **kwargs)

    def clean(self):
        if self.cupo < 1:
            raise ValidationError({"cupo": "El cupo debe ser al menos 1."})
        if self.pk:
            inscritos = self.numero_estudiantes()
            if self.cupo < inscritos:
                raise ValidationError({"cupo": (
                    f"El grupo ya tiene {inscritos} estudiantes; "
                    f"el cupo no puede ser menor.")})

    @property
    def codigo(self):
        """Texto que se usa como 'grupo' en las sesiones del horario (p. ej. 3A)."""
        return f"{self.semestre}{self.paralelo}"

    def numero_estudiantes(self):
        return self.estudiantes.count()

    def cupos_disponibles(self):
        return max(self.cupo - self.numero_estudiantes(), 0)

    # --- Matrícula ---

    def integrar(self, estudiante, por=None):
        """Agrega un estudiante al grupo validando las reglas de matrícula."""
        if self.estudiantes.filter(pk=estudiante.pk).exists():
            raise ValidationError(f"{estudiante.username} ya pertenece a este grupo.")
        if estudiante.semestre != self.semestre:
            raise ValidationError(
                f"{estudiante.username} cursa el semestre {estudiante.semestre}, "
                f"no el {self.semestre}."
            )
        otro = (estudiante.grupos.filter(periodo=self.periodo)
                .exclude(pk=self.pk).first())
        if otro:
            raise ValidationError(
                f"{estudiante.username} ya está en el grupo {otro.codigo} "
                f"del periodo {self.periodo}."
            )
        if self.cupos_disponibles() == 0:
            raise ValidationError(f"El grupo {self.codigo} no tiene cupos.")
        self.estudiantes.add(estudiante)
        MovimientoMatricula.registrar(self, estudiante, MovimientoMatricula.Accion.INTEGRAR, por)

    def retirar(self, estudiante, por=None):
        """Quita un estudiante del grupo."""
        if not self.estudiantes.filter(pk=estudiante.pk).exists():
            raise ValidationError(f"{estudiante.username} no pertenece a este grupo.")
        self.estudiantes.remove(estudiante)
        MovimientoMatricula.registrar(self, estudiante, MovimientoMatricula.Accion.RETIRAR, por)

    def inscribir(self, materia):
        """Inscribe al grupo completo en una materia."""
        if not materia.activa:
            raise ValidationError(f"La materia {materia.codigo} está inactiva.")
        if materia.semestre != self.semestre:
            raise ValidationError(
                f"{materia.codigo} es de semestre {materia.semestre}; "
                f"el grupo es de semestre {self.semestre}."
            )
        if self.materias.filter(pk=materia.pk).exists():
            raise ValidationError(f"El grupo ya está inscrito en {materia.codigo}.")
        self.materias.add(materia)

    def horas_semanales(self):
        return sum(m.horas_semanales for m in self.materias.all())

    def __str__(self):
        return f"{self.codigo} ({self.periodo})"


class MovimientoMatricula(models.Model):
    """Historial de matrícula: quién integró o retiró a cada estudiante y cuándo."""

    class Accion(models.TextChoices):
        INTEGRAR = "integrar", "Integrado"
        RETIRAR = "retirar", "Retirado"

    grupo = models.ForeignKey(GrupoEstudiante, on_delete=models.CASCADE,
                              related_name="movimientos")
    estudiante = models.ForeignKey(Estudiante, on_delete=models.CASCADE,
                                   related_name="movimientos_matricula")
    accion = models.CharField(max_length=10, choices=Accion.choices)
    realizado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                      null=True, blank=True, related_name="+")
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-pk"]

    @classmethod
    def registrar(cls, grupo, estudiante, accion, por=None):
        por = por if getattr(por, "is_authenticated", False) else None
        return cls.objects.create(grupo=grupo, estudiante=estudiante,
                                  accion=accion, realizado_por=por)

    def __str__(self):
        return f"{self.estudiante.username} {self.get_accion_display().lower()} en {self.grupo.codigo}"
