import csv

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.horarios.models import Horario
from apps.horarios.patrones.mediador_sesion import MediadorSesion
from apps.usuarios.decoradores import rol_requerido

from .models import Conflicto
from .patrones.clasificacion import PrioridadPorTipo
from .services import conflictos


def filtros_consulta(request):
    tipo = request.GET.get("tipo") or None
    estado = request.GET.get("estado") or Conflicto.Estado.PENDIENTE
    if tipo is not None and tipo not in Conflicto.Tipo.values:
        raise ValidationError("Tipo de conflicto inválido.")
    if estado not in Conflicto.Estado.values:
        raise ValidationError("Estado de conflicto inválido.")
    periodo = request.GET.get("periodo", "").strip() or None
    if periodo and len(periodo) > 20:
        raise ValidationError("Periodo académico inválido.")
    return {"tipo": tipo, "estado": estado, "periodo": periodo}


@rol_requerido("administrador")
def lista_view(request):
    try:
        filtros = filtros_consulta(request)
    except ValidationError as error:
        return HttpResponseBadRequest(" ".join(error.messages))
    tipo, estado = filtros["tipo"], filtros["estado"]
    clasificador = PrioridadPorTipo()
    mediador = MediadorSesion()
    pendientes = conflictos.consultar(**filtros)
    filas = [
        {
            "conflicto": conflicto,
            "prioridad": clasificador.prioridad(conflicto),
            "sugerencia": conflictos.sugerir(conflicto),
            "alternativas": (mediador.alternativas(conflicto.sesion_2)
                             if conflicto.estado == Conflicto.Estado.PENDIENTE
                             and conflicto.tipo == Conflicto.Tipo.AULA else []),
        }
        for conflicto in clasificador.ordenar(pendientes)
    ]
    resumen = {valor: 0 for valor in Conflicto.Tipo.values}
    for fila in filas:
        resumen[fila["conflicto"].tipo] = resumen.get(fila["conflicto"].tipo, 0) + 1
    return render(request, "conflictos/centro.html", {
        "resumen": resumen,
        "total": len(filas),
        "filas": filas,
        "tipo": tipo,
        "estado": estado,
        "periodo": filtros["periodo"],
        "periodos": Horario.objects.order_by("periodo").values_list("periodo", flat=True).distinct(),
        "tipos": Conflicto.Tipo.choices,
        "estados": Conflicto.Estado.choices,
    })


@rol_requerido("administrador")
@require_POST
def resolver_view(request, pk):
    conflicto = get_object_or_404(Conflicto, pk=pk)
    try:
        conflictos.resolver(conflicto)
        messages.success(request, "Conflicto resuelto.")
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    return redirect("conflictos:lista")


@rol_requerido("administrador")
@require_POST
def revisar_view(request, pk):
    horario = get_object_or_404(Horario, pk=pk)
    encontrados = conflictos.revisar(horario)
    messages.success(request, f"Revisión completa: {len(encontrados)} conflicto(s).")
    return redirect("conflictos:lista")


def celda_csv(valor):
    texto = str(valor)
    if texto.lstrip().startswith(('=', '+', '-', '@')) or texto.startswith(('\t', '\r', '\n')):
        return "'" + texto
    return texto


@rol_requerido("administrador")
def exportar_view(request):
    try:
        filtros = filtros_consulta(request)
    except ValidationError as error:
        return HttpResponseBadRequest(" ".join(error.messages))
    respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
    respuesta['Content-Disposition'] = 'attachment; filename="conflictos.csv"'
    escritor = csv.writer(respuesta)
    escritor.writerow(['ID', 'Periodo', 'Tipo', 'Estado', 'Descripcion'])
    for conflicto in conflictos.consultar(**filtros):
        escritor.writerow([celda_csv(valor) for valor in (
            conflicto.pk, conflicto.sesion_1.horario.periodo, conflicto.tipo,
            conflicto.estado, conflicto.descripcion)])
    return respuesta
