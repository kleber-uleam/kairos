from abc import ABC, abstractmethod

from django.core.exceptions import ValidationError

from .reglas import (
    REGLAS_POR_DEFECTO,
    AulaObligatoria,
    EnlaceObligatorio,
    ReglaRegistrada,
)


# --- Productos: descripción de la sesión ---

class DescriptorSesion(ABC):
    @abstractmethod
    def describir(self, sesion):
        """Devuelve un texto que describe la sesión."""


class DescriptorPresencial(DescriptorSesion):
    def describir(self, sesion):
        return f"{sesion.materia} - Aula {sesion.aula}"


class DescriptorVirtual(DescriptorSesion):
    def describir(self, sesion):
        return f"{sesion.materia} - Enlace: {sesion.aula}"


# --- Fábrica abstracta ---

class FabricaModalidad(ABC):
    """Crea la familia de objetos que corresponde a una modalidad."""

    @abstractmethod
    def crear_reglas(self):
        """Devuelve la lista de reglas de validación."""

    @abstractmethod
    def crear_descriptor(self):
        """Devuelve el descriptor de sesiones."""


def _decoradas(reglas):
    return [ReglaRegistrada(regla) for regla in reglas]


# --- Fábricas concretas ---

class FabricaPresencial(FabricaModalidad):
    def crear_reglas(self):
        return _decoradas([*REGLAS_POR_DEFECTO, AulaObligatoria()])

    def crear_descriptor(self):
        return DescriptorPresencial()


class FabricaVirtual(FabricaModalidad):
    def crear_reglas(self):
        return _decoradas([*REGLAS_POR_DEFECTO, EnlaceObligatorio()])

    def crear_descriptor(self):
        return DescriptorVirtual()


FABRICAS = {
    "presencial": FabricaPresencial,
    "virtual": FabricaVirtual,
}


def obtener_fabrica(modalidad):
    try:
        return FABRICAS[modalidad]()
    except KeyError:
        raise ValidationError(f"Modalidad no válida: {modalidad}")