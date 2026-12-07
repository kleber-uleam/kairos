from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST

from apps.notificaciones.eventos import publicar
from apps.notificaciones.models import Notificacion
from apps.notificaciones.patrones.observer import Evento

from .builders.disponibilidad import DisponibilidadBuilder
from .decoradores import rol_requerido, usuario_actual
from .forms import LoginForm, PerfilForm, RegistroForm
from .models import Administrador, DisponibilidadDocente, Usuario
from .services.acceso import AccesoError, AccesoFacade
from .services.panel import panel_de
from .services.permisos import permisos_de


def inicio_view(request):
    """Entrada de /usuarios/: lleva al panel del rol o al login."""
    if request.user.is_authenticated:
        return redirect(panel_de(usuario_actual(request)))
    return redirect("usuarios:login")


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


@login_required
@require_POST
def logout_view(request):
    logout(request)
    return redirect("inicio")


def registro_view(request):
    form = RegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            AccesoFacade().registrar_usuario(
                Usuario.Rol.ESTUDIANTE,
                form.cleaned_data["username"],
                form.cleaned_data["password1"],
                email=form.cleaned_data.get("email", ""),
                carrera=form.cleaned_data.get("carrera", ""),
                semestre=form.cleaned_data["semestre"],
            )
        except AccesoError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, "Tu cuenta fue creada. Ya puedes iniciar sesión.")
            return redirect("usuarios:login")
    return render(request, "usuarios/registro.html", {"form": form})


# --------------------------------------------------------------------------
# Perfil
# --------------------------------------------------------------------------

@login_required
def perfil_view(request):
    perfil = usuario_actual(request)
    return render(request, "usuarios/perfil.html", {
        "perfil": perfil,
        "permisos": permisos_de(perfil).permisos(),
    })


@login_required
def editar_perfil_view(request):
    form = PerfilForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Tu perfil fue actualizado.")
        return redirect("usuarios:perfil")
    return render(request, "usuarios/formulario.html", {
        "form": form, "titulo": "Editar perfil", "volver": "usuarios:perfil",
    })


@login_required
def cambiar_password_view(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        update_session_auth_hash(request, usuario)  # no cerrar la sesión actual
        messages.success(request, "Tu contraseña fue cambiada.")
        return redirect("usuarios:perfil")
    return render(request, "usuarios/formulario.html", {
        "form": form, "titulo": "Cambiar contraseña", "volver": "usuarios:perfil",
        "boton": "Cambiar contraseña",
    })


# --------------------------------------------------------------------------
# Gestión de usuarios (administrador)
# --------------------------------------------------------------------------

@rol_requerido("administrador")
def lista_usuarios_view(request):
    filtros = {clave: request.GET.get(clave, "").strip()
               for clave in ("q", "rol", "estado")}
    usuarios = Usuario.objects.order_by("rol", "username")
    if filtros["rol"]:
        usuarios = usuarios.filter(rol=filtros["rol"])
    if filtros["estado"]:
        usuarios = usuarios.filter(estado=filtros["estado"])
    if filtros["q"]:
        q = filtros["q"]
        usuarios = usuarios.filter(
            Q(username__icontains=q) | Q(first_name__icontains=q)
            | Q(last_name__icontains=q) | Q(email__icontains=q))
    return render(request, "usuarios/lista.html", {
        "usuarios": usuarios,
        "filtros": filtros,
        "roles": Usuario.Rol.choices,
        "estados": Usuario.Estado.choices,
    })


# --------------------------------------------------------------------------
# Disponibilidad del docente
# --------------------------------------------------------------------------

@rol_requerido("docente")
def disponibilidad_view(request):
    docente = usuario_actual(request)
    if request.method == "POST":
        return _declarar_disponibilidad(request, docente)
    return render(request, "usuarios/disponibilidad.html", {
        "franjas": docente.disponibilidades.order_by("dia", "hora_inicio"),
        "dias": DisponibilidadDocente.DIAS,
    })


@rol_requerido("docente")
@require_POST
def eliminar_disponibilidad_view(request, pk):
    franja = get_object_or_404(usuario_actual(request).disponibilidades, pk=pk)
    franja.delete()
    messages.success(request, "Franja de disponibilidad eliminada.")
    return redirect("usuarios:disponibilidad")


def _declarar_disponibilidad(request, docente):
    dia = request.POST.get("dia", "")
    inicio = request.POST.get("hora_inicio", "")
    fin = request.POST.get("hora_fin", "")
    try:
        DisponibilidadBuilder(docente).dia(int(dia)).franja(inicio, fin).build()
    except (TypeError, ValueError) as error:
        messages.error(request, str(error) or "Revisa el día y la franja.")
        return redirect("usuarios:disponibilidad")

    publicar(Evento(
        tipo=Notificacion.Tipo.DISPONIBILIDAD,
        titulo="Nueva disponibilidad declarada",
        mensaje=(
            f"{docente.get_full_name() or docente.username} declaró "
            f"{_nombre_dia(dia)} {inicio}-{fin}."
        ),
        url=reverse("panel_administrador"),
        destinatarios=_avisados_de_disponibilidad(docente),
    ))
    messages.success(request, "Disponibilidad declarada.")
    return redirect("usuarios:disponibilidad")


def _nombre_dia(dia):
    return dict(DisponibilidadDocente.DIAS).get(int(dia), dia)


def _avisados_de_disponibilidad(docente):
    """Administradores activos; el propio docente recibe copia de su cambio."""
    administradores = Administrador.objects.filter(estado=Usuario.Estado.ACTIVA)
    return (docente, *administradores)
