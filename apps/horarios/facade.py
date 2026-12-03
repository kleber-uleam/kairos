from . import composite, reportes, services
from .adaptadores import AdaptadorCSV
from .mediador import MediadorPublicacion
from .proxy import consultas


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
        return MediadorPublicacion().publicar(horario)

    def clonar(self, horario, *, periodo, nombre):
        return services.clonar_horario(horario, periodo=periodo, nombre=nombre)

    def importar_csv(self, *, periodo, nombre, contenido,
                     modalidad="presencial"):
        sesiones = AdaptadorCSV().adaptar(contenido)
        return services.crear_horario_completo(
            periodo=periodo, nombre=nombre,
            sesiones=sesiones, modalidad=modalidad,
        )

    # --- Lectura (a través del proxy con caché) ---
    def consultar(self, tipo, valor):
        consultas_validas = {
            "grupo": consultas.por_grupo,
            "aula": consultas.por_aula,
            "profesor": consultas.por_profesor,
        }
        if tipo not in consultas_validas:
            raise ValueError(f"Tipo de consulta no válido: {tipo}")
        return consultas_validas[tipo](valor)

    def resumen_horas(self, horario):
        return {
            "total": composite.horas_totales(horario),
            "por_dia": composite.horas_por_dia(horario),
        }

    def reporte(self, horario, tipo="resumen", formato="texto"):
        return reportes.generar_reporte(horario, tipo, formato)


# Instancia lista para usar desde las vistas.
horarios = HorarioFacade()