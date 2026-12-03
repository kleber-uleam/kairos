from . import selectors
from .observadores import ObservadorHorario, eventos_horario


class ConsultasHorario:
    """Interfaz común: consultar sesiones por grupo, aula o profesor."""

    def por_grupo(self, valor):
        return selectors.por_grupo(valor)

    def por_aula(self, valor):
        return selectors.por_aula(valor)

    def por_profesor(self, valor):
        return selectors.por_profesor(valor)


class ProxyConsultasCache(ConsultasHorario, ObservadorHorario):
    """Patrón Proxy: guarda en memoria los resultados de las consultas."""

    def __init__(self, real=None):
        self._real = real or ConsultasHorario()
        self._cache = {}
        self.consultas_reales = 0  # sirve para comprobar el cache en pruebas

    def _obtener(self, tipo, valor):
        clave = (tipo, str(valor))
        if clave not in self._cache:
            self.consultas_reales += 1
            self._cache[clave] = list(getattr(self._real, tipo)(valor))
        return self._cache[clave]

    def por_grupo(self, valor):
        return self._obtener("por_grupo", valor)

    def por_aula(self, valor):
        return self._obtener("por_aula", valor)

    def por_profesor(self, valor):
        return self._obtener("por_profesor", valor)

    def limpiar(self):
        self._cache.clear()

    # Observer: cuando un horario cambia, el cache ya no sirve.
    def actualizar(self, evento, horario):
        self.limpiar()


consultas = ProxyConsultasCache()
eventos_horario.suscribir(consultas)