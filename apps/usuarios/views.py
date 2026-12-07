import csv

from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm, SetPasswordForm
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST

from apps.notificaciones.eventos import publicar
from apps.notificaciones.models import Notificacion
from apps.notificaciones.patrones.observer import Evento

from .builders.disponibilidad import DisponibilidadBuilder
from .decoradores import rol_requerido, usuario_actual
from .forms import CrearCuentaForm, LoginForm, RegistroForm, formulario_perfil
from .models import Administrador, DisponibilidadDocente, Docente, Usuario
from .services.acceso import AccesoError, AccesoFacade
from .services.panel import panel_de
from .mediators import AccesoMediator
from .services.disponibilidad import CambioDisponibilidadInvalido, disponibilidad_de
from .services.estados import TransicionInvalida, estado_de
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
    perfil = usuario_actual(request)
    form = formulario_perfil(perfil)(request.POST or None, instance=perfil)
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

def _usuarios_filtrados(request):
    """Usuarios según los filtros de la lista (se reutiliza en la exportación)."""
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
    return usuarios, filtros


@rol_requerido("administrador")
def lista_usuarios_view(request):
    usuarios, filtros = _usuarios_filtrados(request)
    pagina = Paginator(usuarios, 20).get_page(request.GET.get("pagina"))
    consulta = request.GET.copy()
    consulta.pop("pagina", None)
    return render(request, "usuarios/lista.html", {
        "usuarios": [(u, _transiciones(u)) for u in pagina],
        "pagina": pagina,
        "consulta": consulta.urlencode(),
        "filtros": filtros,
        "roles": Usuario.Rol.choices,
        "estados": Usuario.Estado.choices,
    })


@rol_requerido("administrador")
def exportar_usuarios_view(request):
    """Descarga la lista (con los mismos filtros) como CSV para Excel."""
    usuarios, _ = _usuarios_filtrados(request)
    respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
    respuesta["Content-Disposition"] = 'attachment; filename="usuarios.csv"'
    respuesta.write("\ufeff")  # BOM: Excel reconoce las tildes
    escritor = csv.writer(respuesta)
    escritor.writerow(["Usuario", "Nombres", "Apellidos", "Correo", "Rol", "Estado",
                       "Último acceso"])
    for u in usuarios:
        escritor.writerow([u.username, u.first_name, u.last_name, u.email,
                           u.get_rol_display(), u.get_estado_display(),
                           u.last_login.strftime("%Y-%m-%d %H:%M") if u.last_login else ""])
    return respuesta


@rol_requerido("administrador")
def detalle_usuario_view(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk).especializado()
    contexto = {"usuario": usuario, "transiciones": _transiciones(usuario),
                "historial": usuario.cambios_estado.select_related("realizado_por")[:20]}
    if isinstance(usuario, Docente):
        # Lo que el docente declaró, para tenerlo a mano al armar horarios
        contexto["franjas"] = usuario.disponibilidades.order_by("dia", "hora_inicio")
        contexto["total_horas"], contexto["horas_por_dia"] = usuario.horas_disponibles()
    return render(request, "usuarios/detalle.html", contexto)


@rol_requerido("administrador")
def restablecer_password_view(request, pk):
    """El administrador asigna una contraseña nueva a otra cuenta."""
    usuario = get_object_or_404(Usuario, pk=pk)
    if usuario.pk == request.user.pk:
        messages.error(request, "Para tu propia cuenta usa Cambiar contraseña.")
        return redirect("usuarios:cambiar_password")
    form = SetPasswordForm(usuario, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Contraseña de {usuario.username} restablecida.")
        return redirect("usuarios:detalle", pk=pk)
    return render(request, "usuarios/formulario.html", {
        "form": form, "titulo": f"Restablecer contraseña de {usuario.username}",
        "descripcion": "Comunícale la nueva contraseña; podrá cambiarla desde Mi perfil.",
        "volver": "usuarios:lista", "boton": "Restablecer",
    })


@rol_requerido("administrador")
def crear_cuenta_view(request):
    form = CrearCuentaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        datos = form.cleaned_data
        try:
            cuenta = AccesoFacade().registrar_usuario(
                datos["rol"], datos["username"], datos["password1"],
                email=datos.get("email", ""),
                first_name=datos.get("first_name", ""),
                last_name=datos.get("last_name", ""),
            )
        except AccesoError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, f"Cuenta {cuenta.usuario.username} creada.")
            return redirect("usuarios:lista")
    return render(request, "usuarios/formulario.html", {
        "form": form, "titulo": "Crear cuenta de docente o administrador",
        "descripcion": "La cuenta queda activa y puede iniciar sesión de inmediato.",
        "volver": "usuarios:lista", "boton": "Crear cuenta",
    })


def _transiciones(usuario):
    """Estados a los que puede pasar la cuenta, con su nombre para mostrar."""
    nombres = dict(Usuario.Estado.choices)
    return [(e, nombres[e]) for e in sorted(estado_de(usuario).transiciones_permitidas())]


@rol_requerido("administrador")
@require_POST
def cambiar_estado_view(request, pk):
    """Activa, suspende o bloquea una cuenta usando el State de la cuenta."""
    usuario = get_object_or_404(Usuario, pk=pk)
    nuevo = request.POST.get("estado", "")
    if usuario.pk == request.user.pk:
        messages.error(request, "No puedes cambiar el estado de tu propia cuenta.")
    else:
        try:
            estado_de(usuario).cambiar_a(usuario, nuevo, por=request.user,
                                         motivo=request.POST.get("motivo", "").strip()[:200])
        except (TransicionInvalida, KeyError) as error:
            messages.error(request, str(error))
        else:
            messages.success(request, f"{usuario.username}: cuenta {usuario.get_estado_display().lower()}.")
    volver = request.POST.get("volver", "")
    if not url_has_allowed_host_and_scheme(volver, allowed_hosts={request.get_host()}):
        volver = "usuarios:lista"
    return redirect(volver)


# --------------------------------------------------------------------------
# Disponibilidad del docente
# --------------------------------------------------------------------------

@rol_requerido("docente")
def disponibilidad_view(request):
    docente = usuario_actual(request)
    if request.method == "POST":
        return _declarar_disponibilidad(request, docente)
    total_horas, horas_por_dia = docente.horas_disponibles()
    nombres = dict(Docente.Disponibilidad.choices)
    return render(request, "usuarios/disponibilidad.html", {
        "estado_actual": docente.get_estado_disponibilidad_display(),
        "acepta_clases": disponibilidad_de(docente).acepta_clases,
        "cambios_estado": [(e, nombres[e]) for e in
                           sorted(disponibilidad_de(docente).transiciones_permitidas())],
        "franjas": docente.disponibilidades.order_by("dia", "hora_inicio"),
        "total_horas": total_horas,
        "horas_por_dia": horas_por_dia,
        "dias": DisponibilidadDocente.DIAS,
    })


@rol_requerido("docente")
@require_POST
def eliminar_disponibilidad_view(request, pk):
    franja = get_object_or_404(usuario_actual(request).disponibilidades, pk=pk)
    franja.delete()
    messages.success(request, "Franja de disponibilidad eliminada.")
    return redirect("usuarios:disponibilidad")


@rol_requerido("docente")
@require_POST
def cambiar_estado_disponibilidad_view(request):
    """El docente pasa a disponible, no disponible o en licencia (State + Mediator)."""
    docente = usuario_actual(request)
    try:
        AccesoMediator().cambiar_disponibilidad(docente, request.POST.get("estado", ""))
    except (CambioDisponibilidadInvalido, PermissionError) as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"Ahora estás: {docente.get_estado_disponibilidad_display().lower()}.")
    return redirect("usuarios:disponibilidad")


@rol_requerido("docente")
def editar_disponibilidad_view(request, pk):
    docente = usuario_actual(request)
    franja = get_object_or_404(docente.disponibilidades, pk=pk)
    if request.method == "POST":
        try:
            # Se reemplaza la franja dentro de una transacción: si el Builder
            # rechaza la nueva (jornada, solape...), la original se conserva.
            with transaction.atomic():
                franja.delete()
                (DisponibilidadBuilder(docente)
                 .dia(int(request.POST.get("dia", "")))
                 .modalidad(request.POST.get("modalidad", franja.modalidad))
                 .franja(request.POST.get("hora_inicio", ""),
                         request.POST.get("hora_fin", ""))
                 .build())
        except (TypeError, ValueError) as error:
            messages.error(request, str(error) or "Revisa el día y la franja.")
            return redirect("usuarios:editar_disponibilidad", pk=pk)
        messages.success(request, "Franja actualizada.")
        return redirect("usuarios:disponibilidad")
    return render(request, "usuarios/editar_franja.html", {
        "franja": franja,
        "dias": DisponibilidadDocente.DIAS,
        "modalidades": DisponibilidadDocente.Modalidad.choices,
    })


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
