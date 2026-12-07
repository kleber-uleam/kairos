from django import forms

from .models import Usuario


class RegistroForm(forms.Form):
    """Datos mínimos para crear una cuenta de cualquiera de los tres roles."""

    ROLES = [
        (Usuario.Rol.ESTUDIANTE, "Estudiante"),
        (Usuario.Rol.DOCENTE, "Docente"),
        (Usuario.Rol.ADMINISTRADOR, "Administrador"),
    ]

    rol = forms.ChoiceField(choices=ROLES, initial=Usuario.Rol.ESTUDIANTE,
                            label="Rol")
    username = forms.CharField(max_length=150, label="Nombre de usuario")
    email = forms.EmailField(required=False, label="Correo institucional")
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
