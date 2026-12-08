from .. import selectors, services


class RecursosFacade:
    """Punto de entrada único al módulo de recursos (patrón Facade)."""

    # --- CRUD ---
    def guardar(self, objeto):
        return services.guardar(objeto)

    def crear_aula(self, tipo, **datos):
        return services.crear_aula(tipo, **datos)

    def eliminar(self, objeto):
        eliminadores = {
            "materia": services.eliminar_materia,
            "aula": services.eliminar_aula,
            "aulateorica": services.eliminar_aula,
            "aulalaboratorio": services.eliminar_aula,
            "grupoestudiante": services.eliminar_grupo,
        }
        return eliminadores[objeto._meta.model_name](objeto)

    # --- Matrícula ---
    def integrar(self, grupo, estudiante, por=None):
        return services.integrar(grupo, estudiante, por=por)

    def integrar_varios(self, grupo, estudiantes, por=None):
        return services.integrar_varios(grupo, estudiantes, por=por)

    def retirar(self, grupo, estudiante, por=None):
        return services.retirar(grupo, estudiante, por=por)

    def copiar_grupos(self, periodo_origen, periodo_destino):
        return services.copiar_grupos(periodo_origen, periodo_destino)

    def inscribir_en_todas(self, grupo):
        return services.inscribir_en_todas(grupo)

    def inscribir_grupo(self, grupo, materias):
        return services.inscribir_grupo(grupo, materias)

    def desinscribir_grupo(self, grupo, materia):
        return services.desinscribir_grupo(grupo, materia)

    # --- Reportes ---
    def reporte(self, nombre, /, **filtros):
        """`nombre` va solo por posición: así un filtro llamado `tipo`
        (el tipo de aula) no choca con el nombre del reporte."""
        reportes = {
            "aulas": selectors.reporte_aulas,
            "materias": selectors.reporte_materias,
            "grupos": selectors.reporte_grupos,
            "matricula": selectors.reporte_matricula,
        }
        if nombre not in reportes:
            raise ValueError(f"Tipo de reporte no válido: {nombre}")
        return reportes[nombre](**filtros)


# Instancia lista para usar desde las vistas.
recursos = RecursosFacade()
