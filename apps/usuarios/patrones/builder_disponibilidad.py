from datetime import time

from django.db import transaction

from apps.usuarios.models import Docente, DisponibilidadDocente


class DisponibilidadInvalida(ValueError):
    """La disponibilidad armada no cumple las reglas."""


class DisponibilidadBuilder:
    """Arma la disponibilidad semanal de un docente paso a paso."""

    DIAS_VALIDOS = {valor for valor, _ in DisponibilidadDocente.DIAS}
    # Jornada de la universidad: matutina y vespertina
    JORNADA_INICIO = time(7, 0)
    JORNADA_FIN = time(21, 0)
    MODALIDADES_VALIDAS = set(DisponibilidadDocente.Modalidad.values)

    def __init__(self, docente: Docente):
        self._docente = docente
        self._dia = None
        self._modalidad = DisponibilidadDocente.Modalidad.PRESENCIAL
        self._franjas = []  # (dia, inicio, fin, modalidad)

    def dia(self, dia: int):
        if dia not in self.DIAS_VALIDOS:
            raise DisponibilidadInvalida(f"Día inválido: {dia}")
        self._dia = dia
        return self

    def modalidad(self, modalidad: str):
        if modalidad not in self.MODALIDADES_VALIDAS:
            raise DisponibilidadInvalida(f"Modalidad inválida: {modalidad}")
        self._modalidad = modalidad
        return self

    def franja(self, inicio, fin):
        if self._dia is None:
            raise DisponibilidadInvalida("Indica el día antes de la franja")
        inicio, fin = self._a_hora(inicio), self._a_hora(fin)
        if inicio >= fin:
            raise DisponibilidadInvalida("hora_fin debe ser mayor que hora_inicio")
        if inicio < self.JORNADA_INICIO or fin > self.JORNADA_FIN:
            raise DisponibilidadInvalida(
                f"La franja debe estar dentro de la jornada "
                f"{self.JORNADA_INICIO:%H:%M}-{self.JORNADA_FIN:%H:%M}")
        self._franjas.append((self._dia, inicio, fin, self._modalidad))
        return self

    def build(self):
        if not self._franjas:
            raise DisponibilidadInvalida("No hay franjas para guardar")
        self._validar_solapes()
        with transaction.atomic():
            creadas = DisponibilidadDocente.objects.bulk_create([
                DisponibilidadDocente(
                    docente=self._docente, dia=dia, hora_inicio=ini,
                    hora_fin=fin, modalidad=mod,
                )
                for dia, ini, fin, mod in self._franjas
            ])
        self._franjas = []
        return creadas

    # --- internos ---
    @staticmethod
    def _a_hora(valor):
        return valor if isinstance(valor, time) else time.fromisoformat(valor)

    def _validar_solapes(self):
        ocupadas = list(self._docente.disponibilidades.values_list(
            "dia", "hora_inicio", "hora_fin"))
        for dia, ini, fin, _ in self._franjas:
            for d, i, f in ocupadas:
                if d == dia and ini < f and i < fin:
                    raise DisponibilidadInvalida(
                        f"La franja {ini}-{fin} del día {dia} se solapa con {i}-{f}")
            ocupadas.append((dia, ini, fin))


class DisponibilidadDirector:
    """Recetas predefinidas: sabe qué pasos del builder llamar y en qué orden."""

    @staticmethod
    def jornada_manana(docente, dias=(1, 2, 3, 4, 5)):
        builder = DisponibilidadBuilder(docente)
        for dia in dias:
            builder.dia(dia).franja("07:00", "13:00")
        return builder.build()
    