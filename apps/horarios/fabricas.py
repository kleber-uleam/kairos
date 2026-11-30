from abc import ABC, abstractmethod

from django.core.exceptions import ValidationError

from .reglas import ReglaAsignacion, HorarioEditable, HorasCoherentes


# --- Productos: reglas propias de cada modalidad ---

class AulaObligatoria(ReglaAsignacion):
    def validar(self, horario, datos):
        if not datos.aula or not datos.aula.strip():
            raise ValidationError("Una sesión presencial necesita aula.")


class EnlaceObligatorio(ReglaAsignacion):
    """En modalidad virtual, el campo aula guarda el enlace de la reunión."""

    def validar(self, horario, datos):
        if not datos.aula or not datos.aula.startswith("http"):
            raise ValidationError(
                "Una sesión virtual necesita un enlace que empiece con http."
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


# --- Fábricas concretas ---

class FabricaPresencial(FabricaModalidad):
    def crear_reglas(self):
        return [HorarioEditable(), HorasCoherentes(), AulaObligatoria()]

    def crear_descriptor(self):
        return DescriptorPresencial()


class FabricaVirtual(FabricaModalidad):
    def crear_reglas(self):
        return [HorarioEditable(), HorasCoherentes(), EnlaceObligatorio()]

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