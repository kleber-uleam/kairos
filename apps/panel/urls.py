from django.urls import path

from . import views

# Los tres paneles exponen nombres globales: panel_administrador, panel_docente
# y panel_estudiante son el contrato que devuelven las fábricas de usuarios.
urlpatterns = [
    path("", views.inicio_view, name="inicio"),
    path("panel/administrador/", views.panel_administrador_view, name="panel_administrador"),
    path("panel/docente/", views.panel_docente_view, name="panel_docente"),
    path("panel/estudiante/", views.panel_estudiante_view, name="panel_estudiante"),
]
