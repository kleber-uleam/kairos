from django.urls import path

from . import views

#Creación de listado de URLs para este módulo
app_name = 'recursos'

urlpatterns = [
    path("", views.inicio_view, name="inicio"),

    # Materias
    path("materias/", views.materias_view, name="materias"),
    path("materias/<int:pk>/", views.detalle_materia_view, name="materia_detalle"),
    path("materias/crear/", views.crear_materia_view, name="crear_materia"),
    path("materias/<int:pk>/editar/", views.editar_materia_view, name="editar_materia"),
    path("materias/<int:pk>/eliminar/", views.eliminar_materia_view, name="eliminar_materia"),

    # Aulas
    path("aulas/", views.aulas_view, name="aulas"),
    path("aulas/libres/", views.aulas_libres_view, name="aulas_libres"),
    path("aulas/<int:pk>/", views.detalle_aula_view, name="aula_detalle"),
    path("aulas/crear/<str:tipo>/", views.crear_aula_view, name="crear_aula"),
    path("aulas/<int:pk>/editar/", views.editar_aula_view, name="editar_aula"),
    path("aulas/<int:pk>/alternar/", views.alternar_aula_view, name="alternar_aula"),
    path("aulas/<int:pk>/eliminar/", views.eliminar_aula_view, name="eliminar_aula"),

    # Grupos
    path("mi-matricula/", views.mi_matricula_view, name="mi_matricula"),
    path("grupos/", views.grupos_view, name="grupos"),
    path("grupos/copiar/", views.copiar_grupos_view, name="copiar_grupos"),
    path("grupos/crear/", views.crear_grupo_view, name="crear_grupo"),
    path("grupos/<int:pk>/", views.detalle_grupo_view, name="grupo_detalle"),
    path("grupos/<int:pk>/editar/", views.editar_grupo_view, name="editar_grupo"),
    path("grupos/<int:pk>/eliminar/", views.eliminar_grupo_view, name="eliminar_grupo"),

    # Matrícula
    path("grupos/<int:pk>/integrar/", views.integrar_view, name="integrar"),
    path("grupos/<int:pk>/integrar-varios/", views.integrar_varios_view, name="integrar_varios"),
    path("grupos/<int:pk>/retirar/<int:estudiante_pk>/", views.retirar_view, name="retirar"),
    path("grupos/<int:pk>/inscribir-todas/", views.inscribir_todas_view, name="inscribir_todas"),
    path("grupos/<int:pk>/inscribir/", views.inscribir_grupo_view, name="inscribir_grupo"),
    path("grupos/<int:pk>/materias/<int:materia_pk>/quitar/",
         views.desinscribir_grupo_view, name="desinscribir_grupo"),

    # Reportes
    path("reportes/<str:tipo>/", views.reporte_view, name="reporte"),
]
