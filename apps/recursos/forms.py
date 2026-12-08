from django import forms

from apps.usuarios.models import Estudiante

from .models import AulaLaboratorio, AulaTeorica, GrupoEstudiante, Materia, TipoAula


class MateriaForm(forms.ModelForm):
    class Meta:
        model = Materia
        fields = ["codigo", "nombre", "semestre", "horas_semanales",
                  "modalidad", "tipo_aula", "docentes", "activa"]
        widgets = {"docentes": forms.CheckboxSelectMultiple}


class AulaTeoricaForm(forms.ModelForm):
    class Meta:
        model = AulaTeorica
        fields = ["codigo", "nombre", "edificio", "capacidad",
                  "tiene_proyector", "activa"]


class AulaLaboratorioForm(forms.ModelForm):
    class Meta:
        model = AulaLaboratorio
        fields = ["codigo", "nombre", "edificio", "capacidad",
                  "numero_equipos", "especialidad", "activa"]


# Cada tipo de aula tiene su formulario (mismo criterio que FABRICAS en horarios)
FORMULARIOS_AULA = {
    TipoAula.TEORICA: AulaTeoricaForm,
    TipoAula.LABORATORIO: AulaLaboratorioForm,
}


class GrupoEstudianteForm(forms.ModelForm):
    class Meta:
        model = GrupoEstudiante
        fields = ["periodo", "semestre", "paralelo", "jornada", "cupo"]
        help_texts = {"periodo": "Mismo formato que en horarios, p. ej. 2026-2."}


class IntegrarEstudianteForm(forms.Form):
    estudiante = forms.ModelChoiceField(queryset=Estudiante.objects.none())

    def __init__(self, *args, disponibles=None, **kwargs):
        super().__init__(*args, **kwargs)
        if disponibles is not None:
            self.fields["estudiante"].queryset = disponibles


class InscribirGrupoForm(forms.Form):
    materias = forms.ModelMultipleChoiceField(
        queryset=Materia.objects.none(), widget=forms.CheckboxSelectMultiple
    )

    def __init__(self, *args, disponibles=None, **kwargs):
        super().__init__(*args, **kwargs)
        if disponibles is not None:
            self.fields["materias"].queryset = disponibles
