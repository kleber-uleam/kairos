from django import forms

from .models import Administrador, Docente, Estudiante, Usuario


class RegistroForm(forms.Form):
    """Registro público: solo crea estudiantes.

    Las cuentas de docentes y administradores las crea un administrador,
    así nadie puede darse permisos de administración a sí mismo.
    """

    username = forms.CharField(max_length=150, label="Nombre de usuario")
    email = forms.EmailField(required=False, label="Correo institucional")
    carrera = forms.CharField(max_length=100, required=False, label="Carrera")
    semestre = forms.IntegerField(min_value=1, max_value=10, initial=1,
                                  label="Semestre que cursas")
    password1 = forms.CharField(widget=forms.PasswordInput, label="Contraseña")
    password2 = forms.CharField(widget=forms.PasswordInput,
                                label="Repite la contraseña")

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if Usuario.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Ese nombre de usuario ya existe.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip()
        if email and Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ese correo ya está registrado.")
        return email

    def clean(self):
        datos = super().clean()
        if datos.get("password1") != datos.get("password2"):
            raise forms.ValidationError("Las contraseñas no coinciden.")
        return datos


class LoginForm(forms.Form):
    """Identificador y contraseña; el método elige la estrategia de acceso."""

    METODOS = [
        ("password", "Usuario y contraseña"),
        ("institucional", "Correo institucional"),
    ]

    identificador = forms.CharField(label="Usuario o correo")
    password = forms.CharField(widget=forms.PasswordInput, label="Contraseña")
    metodo = forms.ChoiceField(choices=METODOS, initial="password",
                               label="Método de acceso")


class PerfilForm(forms.ModelForm):
    """Datos que cada usuario puede cambiar de su propia cuenta."""

    class Meta:
        model = Usuario
        fields = ["first_name", "last_name", "email"]
        labels = {"first_name": "Nombres", "last_name": "Apellidos",
                  "email": "Correo institucional"}

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip()
        if email and Usuario.objects.filter(email__iexact=email).exclude(
                pk=self.instance.pk).exists():
            raise forms.ValidationError("Ese correo ya lo usa otra cuenta.")
        return email


class PerfilEstudianteForm(PerfilForm):
    class Meta(PerfilForm.Meta):
        model = Estudiante
        fields = PerfilForm.Meta.fields + ["carrera", "semestre"]


class PerfilDocenteForm(PerfilForm):
    class Meta(PerfilForm.Meta):
        model = Docente
        fields = PerfilForm.Meta.fields + ["especialidad"]


class PerfilAdministradorForm(PerfilForm):
    class Meta(PerfilForm.Meta):
        model = Administrador
        fields = PerfilForm.Meta.fields + ["cargo"]


# Cada rol edita además sus propios datos (misma idea que FACTORIES)
FORMULARIOS_PERFIL = {
    Usuario.Rol.ESTUDIANTE: PerfilEstudianteForm,
    Usuario.Rol.DOCENTE: PerfilDocenteForm,
    Usuario.Rol.ADMINISTRADOR: PerfilAdministradorForm,
}


def formulario_perfil(usuario):
    """Formulario de perfil según el tipo real del usuario."""
    if type(usuario) is Usuario:
        return PerfilForm
    return FORMULARIOS_PERFIL.get(usuario.rol, PerfilForm)


class CrearCuentaForm(forms.Form):
    """El administrador crea cuentas de docentes y de otros administradores."""

    ROLES = [
        (Usuario.Rol.DOCENTE, "Docente"),
        (Usuario.Rol.ADMINISTRADOR, "Administrador"),
    ]

    rol = forms.ChoiceField(choices=ROLES, label="Rol")
    username = forms.CharField(max_length=150, label="Nombre de usuario")
    first_name = forms.CharField(max_length=150, required=False, label="Nombres")
    last_name = forms.CharField(max_length=150, required=False, label="Apellidos")
    email = forms.EmailField(required=False, label="Correo institucional")
    password1 = forms.CharField(widget=forms.PasswordInput, label="Contraseña inicial")
    password2 = forms.CharField(widget=forms.PasswordInput,
                                label="Repite la contraseña")

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if Usuario.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Ese nombre de usuario ya existe.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip()
        if email and Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ese correo ya está registrado.")
        return email

    def clean(self):
        datos = super().clean()
        if datos.get("password1") != datos.get("password2"):
            raise forms.ValidationError("Las contraseñas no coinciden.")
        return datos
