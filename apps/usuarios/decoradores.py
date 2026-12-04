from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def usuario_actual(request):
    """Devuelve el perfil especializado (Docente, Estudiante...) del usuario."""
    return request.user.especializado()


def rol_requerido(*roles):
    """Restringe una vista a los roles indicados y exige sesión iniciada."""

    def decorador(vista):
        @login_required
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            if usuario_actual(request).rol not in roles:
                messages.error(request, "No tienes permiso para acceder a esta sección.")
                return redirect("inicio")
            return vista(request, *args, **kwargs)

        return envoltura

    return decorador
