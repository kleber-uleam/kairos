from django.urls import path

from . import views, vistas_archivos

app_name = "horarios"

urlpatterns = [
    path("", views.lista_view, name="lista"),
    path("crear/", views.crear_horario_view, name="crear"),
    path("importar/", vistas_archivos.importar_view, name="importar"),
    path("consulta/", views.consulta_view, name="consulta"),
    path("<int:pk>/", views.detalle_horario_view, name="detalle"),
    path("<int:pk>/rejilla/", views.rejilla_view, name="rejilla"),
    path("<int:pk>/exportar/", vistas_archivos.exportar_view, name="exportar"),
    path("<int:pk>/sesiones/agregar/", views.agregar_sesion_view, name="agregar_sesion"),
    path("sesiones/<int:pk>/quitar/", views.quitar_sesion_view, name="quitar_sesion"),
    path("sesiones/<int:pk>/mover/", views.mover_sesion_view, name="mover_sesion"),
    path("<int:pk>/publicar/", views.publicar_horario_view, name="publicar"),
]