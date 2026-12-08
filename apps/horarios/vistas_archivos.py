from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from apps.usuarios.decoradores import rol_requerido

from . import acceso
from .models import Horario
from .patrones.facade_horarios import horarios


class ImportarHorarioForm(forms.Form):
    periodo = forms.CharField(max_length=20)
    nombre = forms.CharField(max_length=100)
    modalidad = forms.ChoiceField(choices=Horario.Modalidad.choices)
    archivo = forms.FileField(help_text="Archivo .csv o .json")


@rol_requerido("administrador")
def importar_view(request):
    form = ImportarHorarioForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        try:
            horario = horarios.importar_archivo(
                form.cleaned_data["archivo"],
                periodo=form.cleaned_data["periodo"],
                nombre=form.cleaned_data["nombre"],
                modalidad=form.cleaned_data["modalidad"],
            )
            return redirect("horarios:detalle", pk=horario.pk)
        except ValidationError as error:
            form.add_error(None, error)
    return render(request, "horarios/importar.html", {"form": form})


@login_required
def exportar_view(request, pk):
    horario = get_object_or_404(Horario, pk=pk)
    if not acceso.puede_ver(request.user, horario):
        messages.error(request, "No tienes permiso para exportar este horario.")
        return redirect("horarios:lista")
    formato = request.GET.get("formato", "csv")
    try:
        contenido, estrategia = horarios.exportar(horario, formato)
    except ValidationError as error:
        messages.error(request, error.messages[0])
        return redirect("horarios:detalle", pk=pk)
    respuesta = HttpResponse(
        contenido, content_type=f"{estrategia.content_type}; charset=utf-8"
    )
    respuesta["Content-Disposition"] = (
        f'attachment; filename="horario_{pk}.{estrategia.extension}"'
    )
    return respuesta