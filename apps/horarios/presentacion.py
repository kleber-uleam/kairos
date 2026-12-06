from datetime import time

DIAS = [
    (1, "Lunes"),
    (2, "Martes"),
    (3, "Miércoles"),
    (4, "Jueves"),
    (5, "Viernes"),
    (6, "Sábado"),
]

# Franjas de dos horas, de 07:00 a 21:00.
FRANJAS = [(time(hora), time(hora + 2)) for hora in range(7, 21, 2)]


def _etiqueta(inicio, fin):
    return f"{inicio.strftime('%H:%M')} - {fin.strftime('%H:%M')}"


def _franja_de(hora):
    for inicio, fin in FRANJAS:
        if inicio <= hora < fin:
            return inicio, fin
    return None


def _clave(sesion):
    """Franja de la sesión; si cae fuera de la rejilla, su propia hora manda."""
    return _franja_de(sesion.hora_inicio) or (sesion.hora_inicio, sesion.hora_fin)


def matriz(sesiones):
    """Proyecta las sesiones sobre una rejilla de días 1-6 y franjas de 2 h.

    Ninguna sesión se descarta: las que empiezan fuera de ``FRANJAS``
    (por ejemplo 21:00-23:00) generan su propia fila al final.
    """
    sesiones = list(sesiones)
    extras = sorted({
        _clave(sesion) for sesion in sesiones
        if _franja_de(sesion.hora_inicio) is None
    })
    filas = []
    for inicio, fin in list(FRANJAS) + extras:
        celdas = [{"dia": dia, "sesiones": [], "conflicto": False}
                  for dia, _ in DIAS]
        for sesion in sesiones:
            if _clave(sesion) != (inicio, fin):
                continue
            if 1 <= sesion.dia <= len(celdas):
                celdas[sesion.dia - 1]["sesiones"].append(sesion)
        for celda in celdas:
            celda["conflicto"] = len(celda["sesiones"]) > 1
        filas.append({
            "etiqueta": _etiqueta(inicio, fin),
            "inicio": inicio,
            "fin": fin,
            "celdas": celdas,
        })
    return filas
