from .. import selectors, services
from .adaptador_sesiones import AdaptadorCSV


class HorarioFacade:
    """Punto de entrada único al módulo de horarios (patrón Facade)."""

    # --- Escritura ---
    def crear(self, *, periodo, nombre, modalidad="presencial"):
        return services.crear_horario(
            periodo=periodo, nombre=nombre, modalidad=modalidad
        )

    def crear_completo(self, **kwargs):
        return services.crear_horario_completo(**kwargs)

    def agregar_sesion(self, horario, datos):
        return services.agregar_sesion(horario, datos)

    def quitar_sesion(self, sesion):
        return services.quitar_sesion(sesion)

    def publicar(self, horario):
        return services.publicar_horario(horario)

    def clonar(self, horario, *, periodo, nombre):
        return services.clonar_horario(horario, periodo=periodo, nombre=nombre)

    def importar_csv(self, *, periodo, nombre, contenido,
                     modalidad="presencial"):
        sesiones = AdaptadorCSV().adaptar(contenido)
        return services.crear_horario_completo(
            periodo=periodo, nombre=nombre,
            sesiones=sesiones, modalidad=modalidad,
        )

    # --- Lectura ---
    def consultar(self, tipo, valor):
        consultas = {
            "grupo": selectors.por_grupo,
            "aula": selectors.por_aula,
            "profesor": selectors.por_profesor,
            "estudiante": selectors.por_estudiante,
        }
        if tipo not in consultas:
            raise ValueError(f"Tipo de consulta no válido: {tipo}")
        return consultas[tipo](valor)


# Instancia lista para usar desde las vistas.
horarios = HorarioFacade()