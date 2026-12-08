# Módulo de usuarios y acceso

Registro, inicio de sesión, roles y permisos, gestión de cuentas y disponibilidad
del docente.

## Funcionalidades

| Quién | Qué puede hacer | Ruta |
|---|---|---|
| Cualquiera | Crear cuenta de estudiante | `/usuarios/registro/` |
| Cualquiera | Iniciar sesión con usuario o correo y contraseña | `/usuarios/login/` |
| Cualquiera | Recuperar la contraseña por correo | `/usuarios/recuperar/` |
| Usuario con sesión | Ver y editar su perfil, cambiar contraseña | `/usuarios/perfil/` |
| Docente | Declarar, editar y eliminar franjas; ver horas por semana; cambiar su estado | `/usuarios/disponibilidad/` |
| Administrador | Lista con filtros, paginación y exportación a CSV | `/usuarios/lista/` |
| Administrador | Detalle, historial, activar/suspender/bloquear, restablecer contraseña | `/usuarios/<id>/` |
| Administrador | Crear cuentas de docentes y administradores | `/usuarios/crear/` |

## Clases principales (`models.py`)

- **`Usuario`**: clase base (hereda de `AbstractUser`). Tiene `rol`, `estado` e
  `intentos_fallidos`.
- **`Estudiante`**, **`Docente`** y **`Administrador`**: heredan de `Usuario`. Cada una fija
  su rol con `ROL_FIJO` y agrega sus propios datos (carrera y semestre,
  especialidad, cargo).
- **`DisponibilidadDocente`**: franjas en las que un docente puede dar clase.
- **`CambioEstadoCuenta`**: historial de cambios de estado de cada cuenta.

## Patrones de diseño

| Patrón | Dónde | Para qué |
|---|---|---|
| **Abstract Factory** | `patrones/fabrica_usuarios/` | Cada rol crea su familia de productos: usuario, permisos y panel inicial |
| **Strategy** (autenticación) | `patrones/autenticacion/` | Resolver si el identificador es un usuario o un correo antes de validar la contraseña |
| **Strategy** (permisos) | `services/permisos/` | Cada rol define su conjunto de permisos |
| **State** (cuenta) | `services/estados/` | Pendiente, activa, suspendida o bloqueada: cada estado decide si se puede entrar y a qué estados se puede pasar |
| **State** (disponibilidad) | `services/disponibilidad/` | Disponible, no disponible o en licencia |
| **Builder** + Director | `patrones/builder_disponibilidad.py` | Armar franjas paso a paso validando día, jornada (07:00–21:00) y solapes |
| **Facade** | `patrones/facade_acceso.py` | Punto único para registrar e iniciar sesión (incluye el bloqueo tras 5 intentos fallidos) |
| **Adapter** | `patrones/adaptador_notificador.py` | Adapta `send_mail` de Django a la interfaz `NotificadorBase` |
| **Mediator** | `mediators.py` | Coordina acceso, permisos y disponibilidad sin que se conozcan entre sí |
| **Observer** | `signals.py` | Señales al crear usuarios y al cambiar la disponibilidad |

## Principios SOLID

- **S**: las vistas solo coordinan. Las reglas viven en el Builder, en los estados y en el Facade.
- **O**: para agregar un rol nuevo basta con una fábrica y una estrategia de permisos nuevas, sin tocar las existentes.
- **L**: `Estudiante`, `Docente` y `Administrador` se usan donde se espera un `Usuario`.
- **I**: `GestionaDisponibilidad` (`interfaces.py`) solo la implementa el docente.
- **D**: el Facade recibe un `NotificadorBase` (inyección de dependencias), no una clase concreta.

## Reglas importantes

- El registro público **solo crea estudiantes**. Las cuentas de docentes y
  administradores las crea un administrador.
- Una cuenta **pendiente, suspendida o bloqueada no puede iniciar sesión**.
- Tras **5 intentos fallidos seguidos** la cuenta se bloquea, y se registra en el historial.
  Al reactivarla, el contador vuelve a cero.
- En desarrollo, los correos (por ejemplo, recuperar contraseña) se muestran en
  la consola del servidor.

## Pruebas

```
python manage.py test apps.usuarios
```
