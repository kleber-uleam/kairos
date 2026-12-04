from .base import AutenticadorBase
from .institucional import AutenticadorInstitucional
from .password import AutenticadorPassword

ESTRATEGIAS = {
    "password": AutenticadorPassword,
    "institucional": AutenticadorInstitucional,
}


def obtener_autenticador(nombre: str) -> AutenticadorBase:
    try:
        return ESTRATEGIAS[nombre]()
    except KeyError:
        raise ValueError(f"Estrategia de autenticación desconocida: {nombre}")