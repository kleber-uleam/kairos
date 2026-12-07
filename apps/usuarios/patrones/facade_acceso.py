from django.contrib.auth import login as django_login
from django.db.models import Q

from apps.usuarios.models import Usuario

from .adaptador_notificador import ConsolaNotificador, NotificadorBase
from .autenticacion import obtener_autenticador
from .fabrica_usuarios import obtener_factory
from apps.usuarios.services.estados import estado_de


class AccesoError(Exception):
    """Fallo de registro o de inicio de sesión."""


class AccesoFacade:
    """Punto único de entrada para registrar usuarios e iniciar sesión."""

    # Intentos fallidos seguidos antes de bloquear la cuenta
    MAX_INTENTOS = 5

    def __init__(self, notificador: NotificadorBase | None = None):
        self._notificador = notificador or ConsolaNotificador()

    def registrar_usuario(self, rol, username, password, email="", **extra):
        if Usuario.objects.filter(username=username).exists():
            raise AccesoError("El nombre de usuario ya existe")
        if email and Usuario.objects.filter(email__iexact=email).exists():
            raise AccesoError("El correo ya está registrado")
        try:
            fabrica = obtener_factory(rol)
        except ValueError as e:
            raise AccesoError(str(e))

        cuenta = fabrica.crear_cuenta(username, password, email=email, **extra)
        estado_de(cuenta.usuario).cambiar_a(cuenta.usuario, Usuario.Estado.ACTIVA,
                                            motivo="Cuenta creada")
        if email:
            self._notificador.enviar(email, "Bienvenido a Kairós",
                                     f"Hola {username}, tu cuenta fue creada.")
        return cuenta

    def iniciar_sesion(self, identificador, password, metodo="password", request=None):
        usuario = obtener_autenticador(metodo).autenticar(identificador, password)
        if usuario is None:
            self._registrar_intento_fallido(identificador)
            raise AccesoError("Credenciales inválidas")
        estado = estado_de(usuario)
        if not estado.puede_iniciar_sesion:
            raise AccesoError(estado.mensaje_rechazo)
        if usuario.intentos_fallidos:
            usuario.intentos_fallidos = 0
            usuario.save(update_fields=["intentos_fallidos"])
        if request is not None:
            django_login(request, usuario)
        return usuario

    def _registrar_intento_fallido(self, identificador):
        """Cuenta el fallo y bloquea la cuenta al llegar al máximo (State)."""
        usuario = Usuario.objects.filter(
            Q(username=identificador) | Q(email__iexact=identificador)).first()
        if usuario is None:
            return
        usuario.intentos_fallidos += 1
        usuario.save(update_fields=["intentos_fallidos"])
        estado = estado_de(usuario)
        if (usuario.intentos_fallidos >= self.MAX_INTENTOS
                and Usuario.Estado.BLOQUEADA in estado.transiciones_permitidas()):
            estado.cambiar_a(usuario, Usuario.Estado.BLOQUEADA,
                             motivo=f"{self.MAX_INTENTOS} intentos fallidos de inicio de sesión")
