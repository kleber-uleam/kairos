from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST

from datetime import time

from apps.recursos.selectors import periodos
from apps.notificaciones.eventos import publicar
from apps.notificaciones.models import Notificacion
from apps.notificaciones.patrones.observer import Evento
from apps.usuarios.decoradores import rol_requerido
from apps.usuarios.models import Estudiante

from . import acceso, selectors
from .facade import horarios
from .forms import HorarioForm, SesionClaseForm
from .models import Horario, SesionClase
from .patrones.mediador_sesion import MediadorSesion
from .presentacion import matriz
from .services import DatosSesion


def _horario_visible(request, pk):
    """El horario pedido, o None con aviso si el usuario no puede verlo."""
    horario = get_object_or_404(Horario, pk=pk)
    if acceso.puede_ver(request.user, horario):
        return horario
    messages.error(request, "No tienes permiso para ver este horario.")
    return None


@login_required
def lista_view(request):
    periodo = request.GET.get("periodo") or None
    return render(request, "horarios/lista.html", {
        "horarios": acceso.visibles(request.user, selectors.listado(periodo)),
        "periodo": periodo,
        "periodos": periodos(),
    })


@login_required
def rejilla_view(request, pk):
    horario = _horario_visible(request, pk)
    if horario is None:
        return redirect("horarios:lista")
    return render(request, "horarios/rejilla.html", {
        "horario": horario,
        "matriz": matriz(horario.sesiones.all()),
    })


@rol_requerido("administrador")
def crear_horario_view(request):
    form = HorarioForm(request.POST or None)
    if form.is_valid():
        horario = horarios.crear(**form.cleaned_data)
        return redirect("horarios:detalle", pk=horario.pk)
    return render(request, "horarios/crear.html", {"form": form})


@login_required
def detalle_horario_view(request, pk):
    horario = _horario_visible(request, pk)
    if horario is None:
        return redirect("horarios:lista")
    return render(
        request,
        "horarios/detalle.html",
        {"horario": horario, "sesiones": horario.sesiones.all()},
    )


@rol_requerido("administrador")
def agregar_sesion_view(request, pk):
    horario = get_object_or_404(Horario, pk=pk)
    form = SesionClaseForm(request.POST or None)
    if form.is_valid():
        try:
            horarios.agregar_sesion(horario, DatosSesion(**form.cleaned_data))
            return redirect("horarios:detalle", pk=horario.pk)
        except ValidationError as error:
            form.add_error(None, error)
    return render(
        request, "horarios/agregar_sesion.html", {"form": form, "horario": horario}
    )


@rol_requerido("administrador")
@require_POST
def quitar_sesion_view(request, pk):
    sesion = get_object_or_404(SesionClase, pk=pk)
    horario_pk = sesion.horario_id
    try:
        horarios.quitar_sesion(sesion)
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    return redirect("horarios:detalle", pk=horario_pk)


@rol_requerido("administrador")
@require_POST
def publicar_horario_view(request, pk):
    horario = get_object_or_404(Horario, pk=pk)
    try:
        horarios.publicar(horario)
        messages.success(request, "Horario publicado.")
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    else:
        _avisar(
            {sesion.profesor for sesion in horario.sesiones.select_related("profesor")},
            f"Horario {horario.periodo} publicado",
            f"{horario.nombre} ya está disponible en tu panel docente.",
        )
    return redirect("horarios:detalle", pk=pk)


TIPOS_CONSULTA = [
    ("aula", "Aula"),
    ("profesor", "Docente"),
    ("grupo", "Grupo"),
    ("estudiante", "Estudiante"),
]


@login_required
def consulta_view(request):
    tipo = request.GET.get("tipo") or ""
    valor = request.GET.get("valor") or ""
    periodo = request.GET.get("periodo") or None
    consultado = bool(tipo and valor)
    sesiones = None
    if consultado:
        try:
            sesiones = horarios.consultar(tipo, _objetivo_consulta(tipo, valor))
        except ValueError:
            raise Http404("Tipo de consulta no válido")
        if periodo:
            sesiones = sesiones.filter(horario__periodo=periodo)
    return render(request, "horarios/consulta.html", {
        "sesiones": sesiones,
        "matriz": matriz(sesiones if sesiones is not None else []),
        "consultado": consultado,
        "tipo": tipo,
        "valor": valor,
        "periodo": periodo,
        "periodos": periodos(),
        "tipos": TIPOS_CONSULTA,
    })


@rol_requerido("administrador")
def mover_sesion_view(request, pk):
    sesion = get_object_or_404(SesionClase, pk=pk)
    mediador = MediadorSesion()
    if request.method == "POST":
        try:
            mediador.mover(
                sesion,
                dia=int(request.POST.get("dia") or sesion.dia),
                hora_inicio=_a_hora(request.POST.get("hora_inicio"), sesion.hora_inicio),
                hora_fin=_a_hora(request.POST.get("hora_fin"), sesion.hora_fin),
                aula=request.POST.get("aula") or sesion.aula,
            )
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        except ValueError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, "Sesión movida correctamente.")
            _avisar(
                {sesion.profesor},
                "Cambio en tu horario",
                (f"{sesion.materia} ({sesion.grupo}) pasó a "
                 f"{sesion.get_dia_display()} {sesion.hora_inicio:%H:%M}–"
                 f"{sesion.hora_fin:%H:%M}, aula {sesion.aula}."),
            )
            return redirect("horarios:detalle", pk=sesion.horario_id)
    return render(request, "horarios/mover_sesion.html", {
        "sesion": sesion,
        "alternativas": mediador.alternativas(sesion),
    })


def _a_hora(valor, defecto):
    return time.fromisoformat(valor) if valor else defecto


def _avisar(docentes, titulo, mensaje):
    """Avisa a los docentes implicados por un cambio del horario."""
    destinatarios = tuple(docente for docente in docentes if docente is not None)
    if not destinatarios:
        return
    publicar(Evento(
        tipo=Notificacion.Tipo.HORARIO,
        titulo=titulo,
        mensaje=mensaje,
        url=reverse("panel_docente"),
        destinatarios=destinatarios,
    ))


def _objetivo_consulta(tipo, valor):
    return _estudiante_por(valor) if tipo == "estudiante" else valor


def _estudiante_por(valor):
    consulta = Estudiante.objects.filter(username=valor)
    if str(valor).isdigit():
        consulta = consulta | Estudiante.objects.filter(pk=valor)
    estudiante = consulta.first()
    if estudiante is None:
        raise Http404("Estudiante no encontrado")
    return estudiante