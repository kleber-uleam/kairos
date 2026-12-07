from django.urls import path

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
    path("crear/", views.crear_cuenta_view, name="crear"),
    path("<int:pk>/estado/", views.cambiar_estado_view, name="cambiar_estado"),
    path("disponibilidad/", views.disponibilidad_view, name="disponibilidad"),
    path("disponibilidad/estado/", views.cambiar_estado_disponibilidad_view,
         name="estado_disponibilidad"),
    path("disponibilidad/<int:pk>/editar/", views.editar_disponibilidad_view,
         name="editar_disponibilidad"),
    path("disponibilidad/<int:pk>/eliminar/", views.eliminar_disponibilidad_view,
         name="eliminar_disponibilidad"),
]
