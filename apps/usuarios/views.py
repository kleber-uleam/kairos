from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import LoginForm, RegistroForm
from .services.acceso import AccesoError, AccesoFacade
from .services.panel import panel_de


def login_view(request):
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            usuario = AccesoFacade().iniciar_sesion(
                form.cleaned_data["identificador"],
                form.cleaned_data["password"],
                metodo=form.cleaned_data["metodo"],
                request=request,
            )
        except AccesoError as error:
            form.add_error(None, str(error))
        else:
            messages.success(
                request,
                f"Bienvenido, {usuario.get_full_name() or usuario.username}.",
            )
            return redirect(panel_de(usuario))
    return render(request, "usuarios/login.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("inicio")


def registro_view(request):
    form = RegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            AccesoFacade().registrar_usuario(
                form.cleaned_data["rol"],
                form.cleaned_data["username"],
                form.cleaned_data["password1"],
                email=form.cleaned_data.get("email", ""),
            )
        except AccesoError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, "Tu cuenta fue creada. Ya puedes iniciar sesión.")
            return redirect("usuarios:login")
    return render(request, "usuarios/registro.html", {"form": form})
