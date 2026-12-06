"""Fábrica de aulas: según el tipo crea la subclase correcta."""

from django.core.exceptions import ValidationError

from ..models import AulaLaboratorio, AulaTeorica, TipoAula

CLASES_AULA = {
    TipoAula.TEORICA: AulaTeorica,
    TipoAula.LABORATORIO: AulaLaboratorio,
}


def clase_aula(tipo):
    try:
        return CLASES_AULA[tipo]
    except KeyError:
        raise ValidationError(f"Tipo de aula no válido: {tipo}")


def crear_aula(tipo, **datos):
    return clase_aula(tipo).objects.create(**datos)
