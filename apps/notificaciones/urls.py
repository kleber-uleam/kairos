from django.urls import path

from . import views

app_name = "notificaciones"

urlpatterns = [
    path("", views.bandeja_view, name="bandeja"),
    path("<int:pk>/leida/", views.marcar_leida_view, name="marcar_leida"),
]
