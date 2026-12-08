from abc import ABC, abstractmethod
from django.db.models import F, Q
from apps.horarios.models import Horario, SesionClase
from ..models import Conflicto


class RepositorioSesiones(ABC):
    @abstractmethod
    def cruces(self, horario, datos, excluir=None):
        pass


class RepositorioSesionesDjango(RepositorioSesiones):
    def cruces(self, horario, datos, excluir=None):
        sesiones = SesionClase.objects.filter(
            Q(horario=horario) | Q(horario__estado=Horario.Estado.PUBLICADO),
            horario__periodo=horario.periodo, dia=datos.dia,
            hora_inicio__lt=datos.hora_fin, hora_fin__gt=datos.hora_inicio,
        ).filter(hora_inicio__lt=F("hora_fin")
        ).select_related('horario', 'profesor').order_by('hora_inicio', 'pk')
        if excluir is not None:
            sesiones = sesiones.exclude(pk=excluir)
        return sesiones


class AlmacenConflictos(ABC):
    @abstractmethod
    def consultar(self, **filtros):
        pass

    @abstractmethod
    def obtener_o_crear(self, primera, segunda, tipo, descripcion):
        pass

    @abstractmethod
    def obtener_para_resolver(self, pk):
        pass

    @abstractmethod
    def guardar(self, conflicto, campos):
        pass


class RepositorioConflictos(AlmacenConflictos):
    def obtener_o_crear(self, primera, segunda, tipo, descripcion):
        return Conflicto.objects.get_or_create(
            sesion_1_id=primera, sesion_2_id=segunda, tipo=tipo,
            defaults={'descripcion': descripcion})

    def obtener_para_resolver(self, pk):
        return Conflicto.objects.select_for_update().get(pk=pk)

    def guardar(self, conflicto, campos):
        conflicto.save(update_fields=campos)

    def consultar(self, periodo=None, tipo=None, estado=None, sesion=None):
        consulta = Conflicto.objects.select_related('sesion_1__horario', 'sesion_2__horario',
                                                    'sesion_1__profesor', 'sesion_2__profesor')
        if periodo:
            consulta = consulta.filter(sesion_1__horario__periodo=periodo)
        if tipo:
            consulta = consulta.filter(tipo=tipo)
        if estado:
            consulta = consulta.filter(estado=estado)
        if sesion is not None:
            consulta = consulta.filter(Q(sesion_1_id=sesion) | Q(sesion_2_id=sesion))
        return consulta.order_by('-fecha_deteccion', 'pk')
