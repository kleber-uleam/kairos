from dataclasses import dataclass
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from ..models import Conflicto
from .estrategias import ConflictoDocente, ConflictoGrupo, ConflictoAula, detalle
from .repositorios import RepositorioSesionesDjango, RepositorioConflictos


@dataclass(frozen=True)
class Hallazgo:
    tipo: str
    sesion: object
    descripcion: str


class DetectorConflictos:
    def __init__(self, repositorio=None, estrategias=None):
        self.repositorio = repositorio if repositorio is not None else RepositorioSesionesDjango()
        self.estrategias = tuple(estrategias) if estrategias is not None else (
            ConflictoDocente(), ConflictoGrupo(), ConflictoAula())

    def detectar(self, horario, datos, excluir=None):
        if datos.hora_inicio >= datos.hora_fin:
            return []
        resultado = []
        for sesion in self.repositorio.cruces(horario, datos, excluir):
            for estrategia in self.estrategias:
                mensaje = estrategia.detectar(horario, datos, sesion)
                if mensaje:
                    resultado.append(Hallazgo(estrategia.tipo, sesion, mensaje))
        return resultado


def detectar_conflictos(horario, datos):
    # Contrato utilizado por apps.horarios.reglas.SinConflictos.
    return [h.descripcion for h in DetectorConflictos().detectar(horario, datos)]


class ConflictosFacade:
    def __init__(self, detector=None, repositorio=None):
        self.detector = detector if detector is not None else DetectorConflictos()
        self.repositorio = repositorio if repositorio is not None else RepositorioConflictos()

    @transaction.atomic
    def revisar(self, horario):
        """Registra cruces entre sesiones existentes y evita duplicados."""
        encontrados = {}
        for sesion in horario.sesiones.select_related('horario', 'profesor'):
            for hallazgo in self.detector.detectar(horario, sesion, sesion.pk):
                primera, segunda = sorted((sesion, hallazgo.sesion), key=lambda s: s.pk)
                a, b = primera.pk, segunda.pk
                tipo = dict(Conflicto.Tipo.choices).get(hallazgo.tipo, hallazgo.tipo)
                recurso = {Conflicto.Tipo.DOCENTE: str(primera.profesor),
                           Conflicto.Tipo.GRUPO: primera.grupo,
                           Conflicto.Tipo.AULA: primera.aula}.get(hallazgo.tipo, '')
                descripcion = f'{tipo} {recurso}: {detalle(primera)} / {detalle(segunda)}.'
                conflicto, _ = Conflicto.objects.get_or_create(
                    sesion_1_id=a, sesion_2_id=b, tipo=hallazgo.tipo,
                    defaults={'descripcion': descripcion})
                campos = []
                if conflicto.descripcion != descripcion:
                    conflicto.descripcion = descripcion
                    campos.append('descripcion')
                if conflicto.estado == Conflicto.Estado.RESUELTO:
                    conflicto.estado = Conflicto.Estado.PENDIENTE
                    conflicto.fecha_resolucion = None
                    campos.extend(['estado', 'fecha_resolucion'])
                if campos:
                    conflicto.save(update_fields=campos)
                encontrados[conflicto.pk] = conflicto
        return list(encontrados.values())

    def consultar(self, **filtros):
        return self.repositorio.consultar(**filtros)

    def sugerir(self, conflicto):
        return {
            Conflicto.Tipo.DOCENTE: 'Cambiar docente o franja horaria.',
            Conflicto.Tipo.GRUPO: 'Cambiar la franja horaria de una sesión.',
            Conflicto.Tipo.AULA: 'Asignar otra aula o franja horaria.',
        }[conflicto.tipo]

    @transaction.atomic
    def resolver(self, conflicto):
        """Confirma la resolución después de que horarios corrija la sesión."""
        conflicto = Conflicto.objects.select_for_update().get(pk=conflicto.pk)
        a, b = conflicto.sesion_1, conflicto.sesion_2
        # Comparación directa: no depende de si el otro horario es borrador.
        cruce = (a.horario.periodo == b.horario.periodo and a.dia == b.dia
                 and a.hora_inicio < a.hora_fin and b.hora_inicio < b.hora_fin
                 and a.hora_inicio < b.hora_fin and b.hora_inicio < a.hora_fin)
        estrategias = [e for e in self.detector.estrategias if e.tipo == conflicto.tipo]
        if cruce and not estrategias:
            raise ValidationError('No hay una estrategia para verificar este tipo de conflicto.')
        if cruce and any(e.detectar(a.horario, a, b) for e in estrategias):
            raise ValidationError('El conflicto todavía existe. ' + self.sugerir(conflicto))
        if conflicto.estado != Conflicto.Estado.RESUELTO:
            conflicto.estado = Conflicto.Estado.RESUELTO
            conflicto.fecha_resolucion = timezone.now()
            conflicto.save(update_fields=['estado', 'fecha_resolucion'])
        return conflicto


conflictos = ConflictosFacade()
