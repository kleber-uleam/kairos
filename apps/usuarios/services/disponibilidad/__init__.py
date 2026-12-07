from apps.usuarios.models import Docente
from .base import CambioDisponibilidadInvalido, EstadoDisponibilidad
from .concretos import Disponible, EnLicencia, NoDisponible

ESTADOS = {
    Docente.Disponibilidad.DISPONIBLE: Disponible,
    Docente.Disponibilidad.NO_DISPONIBLE: NoDisponible,
    Docente.Disponibilidad.LICENCIA: EnLicencia,
}


def disponibilidad_de(docente) -> EstadoDisponibilidad:
    return ESTADOS[docente.estado_disponibilidad]()