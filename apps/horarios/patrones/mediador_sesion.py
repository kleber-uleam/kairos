from django.core.exceptions import ValidationError

from apps.conflictos.services import DetectorConflictos
from apps.recursos.models import Aula, GrupoEstudiante, Materia
from apps.usuarios.models import Docente

from ..models import SesionClase
from ..services import DatosSesion
from .reglas import HorarioEditable


class CatalogoDjango:
    """Consultas al catálogo académico que el mediador necesita."""

    def aula(self, codigo):
        aula = Aula.objects.filter(codigo=codigo).first()
        return aula.especializado() if aula is not None else None

    def materia(self, nombre):
        return (Materia.objects.filter(nombre=nombre).first()
                or Materia.objects.filter(codigo=nombre).first())

    def grupo(self, sesion):
        grupos = GrupoEstudiante.objects.filter(periodo=sesion.horario.periodo)
        return next((grupo for grupo in grupos if grupo.codigo == sesion.grupo), None)


class MediadorSesion:
    """Coordina el movimiento de una sesión entre disponibilidad, aula y cruces.

    Depende de dos colaboradores inyectables (detector de conflictos y
    catálogo) para poder sustituirlos en pruebas sin tocar esta clase.
    """

    def __init__(self, detector=None, catalogo=None):
        self._detector = detector if detector is not None else DetectorConflictos()
        self._catalogo = catalogo if catalogo is not None else CatalogoDjango()

    def mover(self, sesion, *, dia=None, hora_inicio=None, hora_fin=None,
              aula=None, profesor=None):
        dia = sesion.dia if dia is None else dia
        inicio = sesion.hora_inicio if hora_inicio is None else hora_inicio
        fin = sesion.hora_fin if hora_fin is None else hora_fin
        aula = sesion.aula if aula is None else aula
        profesor = (sesion.profesor if profesor is None else profesor).especializado()

        HorarioEditable().validar(sesion.horario, None)
        if inicio >= fin:
            raise ValidationError("La hora de inicio debe ser menor que la hora de fin.")

        self._validar_disponibilidad(profesor, dia, inicio, fin)
        aula_catalogo = self._catalogo.aula(aula)
        if aula_catalogo is not None:
            self._validar_aula(sesion, aula_catalogo)

        hallazgos = self._detector.detectar(
            sesion.horario,
            DatosSesion(materia=sesion.materia, profesor=profesor,
                        grupo=sesion.grupo, aula=aula, dia=dia,
                        hora_inicio=inicio, hora_fin=fin),
            excluir=sesion.pk,
        )
        if hallazgos:
            raise ValidationError([hallazgo.descripcion for hallazgo in hallazgos])

        sesion.dia = dia
        sesion.hora_inicio = inicio
        sesion.hora_fin = fin
        sesion.aula = aula
        sesion.profesor = profesor
        sesion.save(update_fields=["dia", "hora_inicio", "hora_fin", "aula", "profesor"])
        return sesion

    def alternativas(self, sesion) -> list:
        """Aulas activas del tipo requerido, con capacidad y libres en la franja."""
        materia = self._catalogo.materia(sesion.materia)
        grupo = self._catalogo.grupo(sesion)
        filas = []
        for aula in Aula.objects.filter(activa=True):
            aula = aula.especializado()
            if materia is not None and not aula.admite(materia):
                continue
            if grupo is not None and not aula.puede_recibir(grupo):
                continue
            if self._ocupada(sesion, aula.codigo):
                continue
            especializada = aula.especializado()
            filas.append({
                "codigo": aula.codigo,
                "descripcion": especializada.describir(),
                "capacidad": especializada.capacidad_efectiva(),
                "libre": True,
            })
        return filas

    def docente_cubre(self, profesor, dia, inicio, fin) -> bool:
        docente = profesor.especializado()
        if not isinstance(docente, Docente):
            return False
        return any(franja.dia == dia
                   and franja.hora_inicio <= inicio
                   and fin <= franja.hora_fin
                   for franja in docente.disponibilidades.all())

    # --- internos ---

    def _validar_disponibilidad(self, profesor, dia, inicio, fin):
        profesor = profesor.especializado()
        if not isinstance(profesor, Docente):
            raise ValidationError(
                "La sesión debe tener asignado un docente.")
        franjas = list(profesor.disponibilidades.all())
        if not franjas:
            # Sin datos no significa "no disponible": se permite programar.
            return
        if not self.docente_cubre(profesor, dia, inicio, fin):
            raise ValidationError(
                f"El docente no está disponible el día {dia} "
                f"de {inicio:%H:%M} a {fin:%H:%M}.")

    def _validar_aula(self, sesion, aula):
        materia = self._catalogo.materia(sesion.materia)
        if materia is not None and not aula.admite(materia):
            raise ValidationError(
                f"El aula {aula.codigo} no admite la materia {materia.nombre}.")
        grupo = self._catalogo.grupo(sesion)
        if grupo is not None and not aula.puede_recibir(grupo):
            raise ValidationError(
                f"El aula {aula.codigo} no tiene capacidad para el grupo {grupo.codigo}.")

    def _ocupada(self, sesion, codigo) -> bool:
        return (SesionClase.objects
                .filter(horario__periodo=sesion.horario.periodo, dia=sesion.dia,
                        aula__iexact=codigo,
                        hora_inicio__lt=sesion.hora_fin,
                        hora_fin__gt=sesion.hora_inicio)
                .exclude(pk=sesion.pk)
                .exists())
