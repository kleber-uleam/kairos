from django.urls import path

from . import views

app_name = "conflictos"

urlpatterns = [
    path("", views.lista_view, name="lista"),
    path("<int:pk>/resolver/", views.resolver_view, name="resolver"),
    path("horarios/<int:pk>/revisar/", views.revisar_view, name="revisar"),
]
