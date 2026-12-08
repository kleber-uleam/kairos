"""Carga datos de demostración reproducibles para Kairós.

El comando es idempotente: cada pieza se busca por su clave natural antes de
crearla. `--limpiar` borra solo lo que este mismo comando siembra.
"""

from datetime import time

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.conflictos.services import conflictos
from apps.horarios.models import Horario, SesionClase
from apps.horarios.patrones.mediador_sesion import MediadorSesion
from apps.horarios.services import publicar_horario
from apps.notificaciones.eventos import publicar
from apps.notificaciones.models import Notificacion
from apps.notificaciones.patrones.observer import Evento
from apps.recursos.models import Aula, GrupoEstudiante, Materia, TipoAula
from apps.recursos.services import crear_aula, inscribir_grupo, integrar
from apps.usuarios.builders.disponibilidad import DisponibilidadDirector
from apps.usuarios.factories import obtener_factory
from apps.usuarios.models import DisponibilidadDocente, Estudiante, Usuario
from apps.usuarios.services.estados import estado_de

PERIODO = "2026-1"
PASSWORD = "kairos2026"
CARRERA = "Ingeniería en Sistemas"

ADMIN = {"username": "admin", "first_name": "Roberto", "last_name": "Méndez",
         "cargo": "Decano"}

DOCENTES = [
    {"username": "e.ramos", "first_name": "Elena", "last_name": "Ramos",
     "especialidad": "Sistemas Distribuidos"},
    {"username": "c.morales", "first_name": "Carlos", "last_name": "Morales",
     "especialidad": "Inteligencia Artificial"},
    {"username": "g.paz", "first_name": "Gabriela", "last_name": "Piz",
     "especialidad": "Redes y Telecomunicaciones"},
    {"username": "f.ruiz", "first_name": "Fernando", "last_name": "Ruiz",
     "especialidad": "Compiladores"},
    {"username": "m.valenzuela", "first_name": "Mateo", "last_name": "Valenzuela",
     "especialidad": "Arquitectura de Software"},
]

ESTUDIANTES = [
    {"username": "estudiante.demo", "first_name": "Ana", "last_name": "Torres", "semestre": 6},
    {"username": "l.velez", "first_name": "Luis", "last_name": "Vélez", "semestre": 6},
    {"username": "p.cevallos", "first_name": "Paula", "last_name": "Cevallos", "semestre": 6},
    {"username": "j.manrique", "first_name": "José", "last_name": "Manrique", "semestre": 6},
    {"username": "m.aguirre", "first_name": "María", "last_name": "Aguirre", "semestre": 6},
    {"username": "s.bravo", "first_name": "Sofía", "last_name": "Bravo", "semestre": 6},
    {"username": "d.cordova", "first_name": "Diego", "last_name": "Córdova", "semestre": 6},
    {"username": "k.espinoza", "first_name": "Karla", "last_name": "Espinoza", "semestre": 6},
    {"username": "a.garcia", "first_name": "Andrés", "last_name": "García", "semestre": 7},
    {"username": "r.herrera", "first_name": "Rosa", "last_name": "Herrera", "semestre": 7},
    {"username": "v.leon", "first_name": "Víctor", "last_name": "León", "semestre": 7},
    {"username": "t.mendoza", "first_name": "Tatiana", "last_name": "Mendoza", "semestre": 7},
]

MATERIAS = [
    {"codigo": "SD-601", "nombre": "Sistemas Distribuidos", "semestre": 6,
     "horas_semanales": 4, "tipo_aula": TipoAula.LABORATORIO},
    {"codigo": "RD-602", "nombre": "Redes y Telecomunicaciones", "semestre": 6,
     "horas_semanales": 4, "tipo_aula": TipoAula.LABORATORIO},
    {"codigo": "CO-603", "nombre": "Compiladores", "semestre": 6,
     "horas_semanales": 4, "tipo_aula": TipoAula.TEORICA},
    {"codigo": "IA-701", "nombre": "Inteligencia Artificial", "semestre": 7,
     "horas_semanales": 4, "tipo_aula": TipoAula.TEORICA},
    {"codigo": "AR-702", "nombre": "Arquitectura de Software", "semestre": 7,
     "horas_semanales": 3, "tipo_aula": TipoAula.LABORATORIO},
    {"codigo": "SI-703", "nombre": "Seguridad Informática", "semestre": 7,
     "horas_semanales": 3, "tipo_aula": TipoAula.LABORATORIO},
]

TEORICAS = [
    {"codigo": "A-101", "capacidad": 40},
    {"codigo": "A-201", "capacidad": 45},
    {"codigo": "A-202", "capacidad": 35},
    {"codigo": "B-204", "capacidad": 30},
]

LABORATORIOS = [
    {"codigo": "C-101", "capacidad": 30, "numero_equipos": 24},
    {"codigo": "C-102", "capacidad": 30, "numero_equipos": 22},
    {"codigo": "R-101", "capacidad": 28, "numero_equipos": 20},
    {"codigo": "R-201", "capacidad": 26, "numero_equipos": 18},
    {"codigo": "L-302", "capacidad": 32, "numero_equipos": 25},
]

GRUPOS = [
    {"semestre": 6, "paralelo": "A", "cupo": 40,
     "materias": ["SD-601", "RD-602", "CO-603"],
     "estudiantes": ["estudiante.demo", "l.velez", "p.cevallos", "j.manrique"]},
    {"semestre": 6, "paralelo": "B", "cupo": 40,
     "materias": ["SD-601", "RD-602", "CO-603"],
     "estudiantes": ["m.aguirre", "s.bravo", "d.cordova", "k.espinoza"]},
    {"semestre": 7, "paralelo": "A", "cupo": 35,
     "materias": ["IA-701", "AR-702", "SI-703"],
     "estudiantes": ["a.garcia", "r.herrera", "v.leon", "t.mendoza"]},
]

# (día, inicio, fin, grupo, materia, docente, aula)
SESIONES = [
    (1, "07:00", "09:00", "6A", "Sistemas Distribuidos", "e.ramos", "C-101"),
    (1, "07:00", "09:00", "7A", "Inteligencia Artificial", "c.morales", "A-201"),
    (1, "09:00", "11:00", "6A", "Redes y Telecomunicaciones", "g.paz", "R-101"),
    (1, "09:00", "11:00", "7A", "Seguridad Informática", "m.valenzuela", "R-201"),
    (1, "11:00", "13:00", "6A", "Compiladores", "f.ruiz", "A-101"),
    (2, "07:00", "09:00", "6A", "Compiladores", "f.ruiz", "A-101"),
    (2, "07:00", "09:00", "6B", "Sistemas Distribuidos", "e.ramos", "C-101"),
    (2, "09:00", "11:00", "7A", "Arquitectura de Software", "m.valenzuela", "C-102"),
    (2, "11:00", "13:00", "6B", "Redes y Telecomunicaciones", "g.paz", "R-101"),
    (2, "14:00", "16:00", "7A", "Inteligencia Artificial", "c.morales", "A-202"),
    (3, "07:00", "09:00", "6A", "Sistemas Distribuidos", "e.ramos", "C-101"),
    (3, "07:00", "09:00", "6B", "Redes y Telecomunicaciones", "g.paz", "R-101"),
    (3, "09:00", "11:00", "6B", "Compiladores", "f.ruiz", "A-101"),
    (3, "11:00", "13:00", "7A", "Arquitectura de Software", "m.valenzuela", "C-102"),
    (4, "07:00", "09:00", "6A", "Redes y Telecomunicaciones", "g.paz", "R-101"),
    (4, "07:00", "09:00", "7A", "Inteligencia Artificial", "c.morales", "A-201"),
    (4, "09:00", "11:00", "6B", "Sistemas Distribuidos", "e.ramos", "C-101"),
    (4, "11:00", "13:00", "6A", "Compiladores", "f.ruiz", "A-101"),
    (4, "14:00", "16:00", "7A", "Seguridad Informática", "m.valenzuela", "R-201"),
    (5, "07:00", "09:00", "6B", "Compiladores", "f.ruiz", "A-101"),
    (5, "09:00", "11:00", "6A", "Sistemas Distribuidos", "e.ramos", "C-101"),
    (5, "09:00", "11:00", "6B", "Redes y Telecomunicaciones", "g.paz", "R-101"),
    # Par en conflicto: el viernes a las 11:00 dos grupos se cruzan en C-101.
    # La revisión deja el conflicto registrado y luego se corrige el aula de la
    # segunda sesión, para que la consola demuestre un cierre real.
    (5, "11:00", "13:00", "6B", "Sistemas Distribuidos", "e.ramos", "C-101"),
    (5, "11:00", "13:00", "7A", "Arquitectura de Software", "m.valenzuela", "C-101"),
]

AULA_CORREGIDA = "C-102"


def _hora(valor):
    return time.fromisoformat(valor)


def activar(cuenta):
    """Las cuentas nacen pendientes: sin activarlas nadie puede iniciar sesión."""
    if cuenta.estado == Usuario.Estado.PENDIENTE:
        estado_de(cuenta).cambiar_a(cuenta, Usuario.Estado.ACTIVA,
                                    motivo="Cuenta de demostración")
    return cuenta


def usuario(rol, datos, password, **extra):
    """Crea la cuenta con su fábrica si aún no existe (clave: username)."""
    existente = Usuario.objects.filter(username=datos["username"]).first()
    if existente is not None:
        return activar(existente.especializado())
    return activar(obtener_factory(rol).crear_usuario(datos["username"], password, **extra))


def sembrar_admin(password):
    rol = Usuario.Rol.ADMINISTRADOR
    return usuario(rol, ADMIN, password,
                   first_name=ADMIN["first_name"], last_name=ADMIN["last_name"],
                   cargo=ADMIN["cargo"])


def sembrar_docentes(password):
    docentes = {}
    for datos in DOCENTES:
        docente = usuario(Usuario.Rol.DOCENTE, datos, password,
                          first_name=datos["first_name"],
                          last_name=datos["last_name"],
                          especialidad=datos["especialidad"])
        if not docente.disponibilidades.exists():
            DisponibilidadDirector.jornada_manana(docente)
        docentes[docente.username] = docente
    return docentes


def sembrar_estudiantes(password):
    for datos in ESTUDIANTES:
        usuario(Usuario.Rol.ESTUDIANTE, datos, password,
                first_name=datos["first_name"], last_name=datos["last_name"],
                semestre=datos["semestre"], carrera=CARRERA)


def sembrar_materias():
    materias = {}
    for datos in MATERIAS:
        materia, _ = Materia.objects.get_or_create(
            codigo=datos["codigo"],
            defaults={campo: valor for campo, valor in datos.items()
                      if campo != "codigo"})
        materias[materia.codigo] = materia
    return materias


def asegurar_aula(tipo, **datos):
    aula = Aula.objects.filter(codigo=datos["codigo"]).first()
    return aula.especializado() if aula is not None else crear_aula(tipo, **datos)


def sembrar_aulas():
    for datos in TEORICAS:
        asegurar_aula(TipoAula.TEORICA, **datos)
    for datos in LABORATORIOS:
        asegurar_aula(TipoAula.LABORATORIO, **datos)


def sembrar_grupos(periodo, materias):
    for datos in GRUPOS:
        grupo, _ = GrupoEstudiante.objects.get_or_create(
            periodo=periodo, semestre=datos["semestre"],
            paralelo=datos["paralelo"], defaults={"cupo": datos["cupo"]})
        nuevas = [materias[codigo] for codigo in datos["materias"]
                  if not grupo.materias.filter(codigo=codigo).exists()]
        if nuevas:
            inscribir_grupo(grupo, nuevas)
        for username in datos["estudiantes"]:
            estudiante = Estudiante.objects.get(username=username)
            if not grupo.estudiantes.filter(pk=estudiante.pk).exists():
                integrar(grupo, estudiante)


def sembrar_horario(periodo, docentes):
    horario, _ = Horario.objects.get_or_create(
        periodo=periodo, nombre=f"Horario demo {periodo}")
    for dia, inicio, fin, grupo, materia, docente, aula in SESIONES:
        SesionClase.objects.get_or_create(
            horario=horario, materia=materia, grupo=grupo, dia=dia,
            hora_inicio=_hora(inicio),
            defaults={"hora_fin": _hora(fin),
                      "profesor": docentes[docente], "aula": aula})
    return horario


def corregir_cruce(horario):
    """Registra el cruce sembrado y deja el aula corregida para poder cerrarlo."""
    conflictos.revisar(horario)
    sesion = (SesionClase.objects
              .filter(horario=horario, grupo="7A", aula="C-101", dia=5)
              .first())
    if sesion is not None:
        MediadorSesion().mover(sesion, aula=AULA_CORREGIDA)


def publicar_si_hace_falta(horario):
    if horario.estado != Horario.Estado.PUBLICADO:
        publicar_horario(horario)


def avisar(horario, docentes):
    titulo = f"Horario {horario.periodo} publicado"
    if Notificacion.objects.filter(titulo=titulo).exists():
        return
    publicar(Evento(
        tipo="horario", titulo=titulo,
        mensaje="Tu horario del periodo ya está disponible en el panel docente.",
        url="/panel/docente/", destinatarios=tuple(docentes.values())))


def limpiar():
    """Borra solo los datos que siembra este comando, en orden de dependencias."""
    Notificacion.objects.all().delete()
    from apps.conflictos.models import Conflicto

    Conflicto.objects.all().delete()
    SesionClase.objects.all().delete()
    Horario.objects.all().delete()
    GrupoEstudiante.objects.all().delete()
    Materia.objects.all().delete()
    Aula.objects.all().delete()
    DisponibilidadDocente.objects.all().delete()
    Usuario.objects.filter(username__in=nombres_demo()).delete()


def nombres_demo():
    return ([ADMIN["username"]]
            + [datos["username"] for datos in DOCENTES]
            + [datos["username"] for datos in ESTUDIANTES])


class Command(BaseCommand):
    help = "Carga los datos de demostración (idempotente)."

    def add_arguments(self, parser):
        parser.add_argument("--periodo", default=PERIODO)
        parser.add_argument("--password", default=PASSWORD)
        parser.add_argument("--limpiar", action="store_true",
                            help="Borra los datos del demo antes de sembrar.")

    def handle(self, *args, **opciones):
        periodo = opciones["periodo"]
        password = opciones["password"]
        with transaction.atomic():
            if opciones["limpiar"]:
                limpiar()
            sembrar_admin(password)
            docentes = sembrar_docentes(password)
            sembrar_estudiantes(password)
            materias = sembrar_materias()
            sembrar_aulas()
            sembrar_grupos(periodo, materias)
            horario = sembrar_horario(periodo, docentes)
            corregir_cruce(horario)
            publicar_si_hace_falta(horario)
            avisar(horario, docentes)
        self.stdout.write(self.style.SUCCESS(
            f"Datos de demostración listos para el periodo {periodo}."))
