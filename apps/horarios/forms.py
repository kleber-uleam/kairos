from django import forms

from apps.usuarios.models import Docente, Usuario

from .models import Horario, SesionClase


class HorarioForm(forms.ModelForm):
    class Meta:
        model = Horario
        fields = ["periodo", "nombre", "modalidad"]


class SesionClaseForm(forms.ModelForm):
    class Meta:
        model = SesionClase
        fields = [
            "materia", "profesor", "grupo", "aula",
            "dia", "hora_inicio", "hora_fin",
        ]
        widgets = {
            "hora_inicio": forms.TimeInput(attrs={"type": "time"}),
            "hora_fin": forms.TimeInput(attrs={"type": "time"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo docentes activos: una sesión no puede quedar a cargo de un
        # estudiante o de un administrador.
        self.fields["profesor"].queryset = (
            Docente.objects.filter(estado=Usuario.Estado.ACTIVA)
            .order_by("last_name", "first_name", "username")
        )