from django import forms
from django.core.exceptions import ValidationError

from apps.usuarios.models import Estudiante

from .models import normalizar_codigo, Aula, AulaLaboratorio, AulaTeorica, GrupoEstudiante, Materia, TipoAula


class CodigoNormalizadoMixin:
    """Valida el código ya normalizado: 'b 204' y 'B-204' cuentan como repetidos.

    Cada formulario indica en `modelo_codigo` en qué tabla se buscan repetidos
    (las aulas teóricas y de laboratorio comparten códigos con Aula).
    """
    modelo_codigo = None

    def clean_codigo(self):
        codigo = normalizar_codigo(self.cleaned_data["codigo"])
        repetido = (self.modelo_codigo.objects.filter(codigo=codigo)
                    .exclude(pk=self.instance.pk).exists())
        if repetido:
            raise forms.ValidationError(f"Ya existe un registro con el código {codigo}.")
        return codigo


class MateriaForm(CodigoNormalizadoMixin, forms.ModelForm):
    modelo_codigo = Materia

    class Meta:
        model = Materia
        fields = ["codigo", "nombre", "semestre", "horas_semanales",
                  "modalidad", "tipo_aula", "docentes", "prerrequisitos", "activa"]
        widgets = {"docentes": forms.CheckboxSelectMultiple,
                   "prerrequisitos": forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:  # una materia no se ofrece como su propio prerrequisito
            self.fields["prerrequisitos"].queryset = Materia.objects.exclude(pk=self.instance.pk)

    def clean_prerrequisitos(self):
        candidatas = self.cleaned_data.get("prerrequisitos")
        materia = self.instance
        materia.semestre = self.cleaned_data.get("semestre") or materia.semestre
        materia.codigo = self.cleaned_data.get("codigo") or materia.codigo
        try:
            materia.validar_prerrequisitos(candidatas or [])
        except ValidationError as error:
            raise forms.ValidationError(error.messages)
        return candidatas


class AulaTeoricaForm(CodigoNormalizadoMixin, forms.ModelForm):
    modelo_codigo = Aula

    class Meta:
        model = AulaTeorica
        fields = ["codigo", "nombre", "edificio", "capacidad",
                  "tiene_proyector", "activa"]


class AulaLaboratorioForm(CodigoNormalizadoMixin, forms.ModelForm):
    modelo_codigo = Aula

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


class IntegrarVariosForm(forms.Form):
    estudiantes = forms.ModelMultipleChoiceField(
        queryset=Estudiante.objects.none(), widget=forms.CheckboxSelectMultiple
    )

    def __init__(self, *args, disponibles=None, **kwargs):
        super().__init__(*args, **kwargs)
        if disponibles is not None:
            self.fields["estudiantes"].queryset = disponibles


class InscribirGrupoForm(forms.Form):
    materias = forms.ModelMultipleChoiceField(
        queryset=Materia.objects.none(), widget=forms.CheckboxSelectMultiple
    )

    def __init__(self, *args, disponibles=None, **kwargs):
        super().__init__(*args, **kwargs)
        if disponibles is not None:
            self.fields["materias"].queryset = disponibles


class AulasLibresForm(forms.Form):
    DIAS = [(1, "Lunes"), (2, "Martes"), (3, "Miércoles"), (4, "Jueves"),
            (5, "Viernes"), (6, "Sábado")]

    dia = forms.TypedChoiceField(choices=DIAS, coerce=int, label="Día")
    hora_inicio = forms.TimeField(label="Desde", widget=forms.TimeInput(attrs={"type": "time"}))
    hora_fin = forms.TimeField(label="Hasta", widget=forms.TimeInput(attrs={"type": "time"}))
    tipo = forms.ChoiceField(choices=[("", "Cualquier tipo")] + list(TipoAula.choices),
                             required=False, label="Tipo")
    periodo = forms.CharField(max_length=20, required=False, label="Periodo",
                              widget=forms.TextInput(attrs={"placeholder": "2026-2"}))
    capacidad_minima = forms.IntegerField(min_value=1, required=False,
                                          label="Capacidad mínima",
                                          help_text="Estudiantes que deben caber")

    def clean(self):
        datos = super().clean()
        inicio, fin = datos.get("hora_inicio"), datos.get("hora_fin")
        if inicio and fin and inicio >= fin:
            raise forms.ValidationError("La hora de fin debe ser mayor que la de inicio.")
        return datos


class CopiarGruposForm(forms.Form):
    origen = forms.ChoiceField(label="Copiar desde el periodo")
    destino = forms.CharField(max_length=20, label="Al periodo",
                              widget=forms.TextInput(attrs={"placeholder": "2027-1"}))

    def __init__(self, *args, periodos=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["origen"].choices = [(p, p) for p in periodos]

    def clean_destino(self):
        return self.cleaned_data["destino"].strip()
