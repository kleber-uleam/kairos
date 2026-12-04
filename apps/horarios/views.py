from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.recursos.selectors import periodos

from . import selectors
from .facade import horarios
from .forms import HorarioForm, SesionClaseForm
from .models import Horario, SesionClase
from .presentacion import matriz
from .services import DatosSesion


def lista_view(request):
    periodo = request.GET.get("periodo") or None
    return render(request, "horarios/lista.html", {
        "horarios": selectors.listado(periodo),
        "periodo": periodo,
        "periodos": periodos(),
    })


def rejilla_view(request, pk):
    horario = get_object_or_404(Horario, pk=pk)
    return render(request, "horarios/rejilla.html", {
        "horario": horario,
        "matriz": matriz(horario.sesiones.all()),
    })


def crear_horario_view(request):
    form = HorarioForm(request.POST or None)
    if form.is_valid():
        horario = horarios.crear(**form.cleaned_data)
        return redirect("horarios:detalle", pk=horario.pk)
    return render(request, "horarios/crear.html", {"form": form})


def detalle_horario_view(request, pk):
    horario = get_object_or_404(Horario, pk=pk)
    return render(
        request,
        "horarios/detalle.html",
        {"horario": horario, "sesiones": horario.sesiones.all()},
    )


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


@require_POST
def quitar_sesion_view(request, pk):
    sesion = get_object_or_404(SesionClase, pk=pk)
    horario_pk = sesion.horario_id
    try:
        horarios.quitar_sesion(sesion)
    except ValidationError as error:
        messages.error(request, error.message)
    return redirect("horarios:detalle", pk=horario_pk)


@require_POST
def publicar_horario_view(request, pk):
    horario = get_object_or_404(Horario, pk=pk)
    try:
        horarios.publicar(horario)
        messages.success(request, "Horario publicado.")
    except ValidationError as error:
        messages.error(request, error.message)
    return redirect("horarios:detalle", pk=pk)


def consulta_view(request, tipo, valor):
    try:
        sesiones = horarios.consultar(tipo, valor)
    except ValueError:
        raise Http404("Tipo de consulta no válido")
    return render(
        request,
        "horarios/consulta.html",
        {"sesiones": sesiones, "tipo": tipo, "valor": valor},
    )