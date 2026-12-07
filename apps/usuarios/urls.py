from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = "usuarios"

urlpatterns = [
    path("", views.inicio_view, name="inicio"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("registro/", views.registro_view, name="registro"),
    path("perfil/", views.perfil_view, name="perfil"),
    path("perfil/editar/", views.editar_perfil_view, name="editar_perfil"),
    path("perfil/password/", views.cambiar_password_view, name="cambiar_password"),
    path("lista/", views.lista_usuarios_view, name="lista"),
    path("lista/exportar/", views.exportar_usuarios_view, name="exportar"),
    path("crear/", views.crear_cuenta_view, name="crear"),
    path("<int:pk>/", views.detalle_usuario_view, name="detalle"),
    path("<int:pk>/password/", views.restablecer_password_view, name="restablecer_password"),
    path("<int:pk>/estado/", views.cambiar_estado_view, name="cambiar_estado"),
    # Recuperar contraseña (vistas de Django con plantillas propias)
    path("recuperar/", auth_views.PasswordResetView.as_view(
        template_name="usuarios/formulario.html",
        email_template_name="usuarios/recuperar/correo.txt",
        subject_template_name="usuarios/recuperar/asunto.txt",
        success_url=reverse_lazy("usuarios:recuperar_enviado"),
        extra_context={"titulo": "Recuperar contraseña", "volver": "usuarios:login",
                       "boton": "Enviar enlace",
                       "descripcion": "Escribe el correo de tu cuenta y te enviaremos un enlace."},
    ), name="recuperar"),
    path("recuperar/enviado/", auth_views.PasswordResetDoneView.as_view(
        template_name="usuarios/recuperar/mensaje.html",
        extra_context={"titulo": "Revisa tu correo",
                       "mensaje": "Si el correo pertenece a una cuenta, te enviamos un enlace para restablecer la contraseña."},
    ), name="recuperar_enviado"),
    path("recuperar/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="usuarios/formulario.html",
        success_url=reverse_lazy("usuarios:recuperar_listo"),
        extra_context={"titulo": "Elige una nueva contraseña", "volver": "usuarios:login",
                       "boton": "Guardar contraseña"},
    ), name="recuperar_confirmar"),
    path("recuperar/listo/", auth_views.PasswordResetCompleteView.as_view(
        template_name="usuarios/recuperar/mensaje.html",
        extra_context={"titulo": "Contraseña restablecida",
                       "mensaje": "Ya puedes iniciar sesión con tu nueva contraseña."},
    ), name="recuperar_listo"),
    path("disponibilidad/", views.disponibilidad_view, name="disponibilidad"),
    path("disponibilidad/estado/", views.cambiar_estado_disponibilidad_view,
         name="estado_disponibilidad"),
    path("disponibilidad/<int:pk>/editar/", views.editar_disponibilidad_view,
         name="editar_disponibilidad"),
    path("disponibilidad/<int:pk>/eliminar/", views.eliminar_disponibilidad_view,
         name="eliminar_disponibilidad"),
]
