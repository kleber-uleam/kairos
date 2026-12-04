from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import selectors


@login_required
def bandeja_view(request):
    return render(request, "notificaciones/bandeja.html", {
        "notificaciones": selectors.bandeja(request.user),
    })


@login_required
@require_POST
def marcar_leida_view(request, pk):
    notificacion = get_object_or_404(selectors.bandeja(request.user), pk=pk)
    notificacion.marcar_leida()
    destino = notificacion.url
    if not destino or not url_has_allowed_host_and_scheme(
            destino, allowed_hosts={request.get_host()}):
        destino = reverse("notificaciones:bandeja")
    return redirect(destino)
