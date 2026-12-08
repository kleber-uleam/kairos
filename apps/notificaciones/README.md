# Módulo de notificaciones

Bandeja de avisos de cada usuario y el bus de eventos que la alimenta cuando
cambia un horario.

## Funcionalidades

| Quién | Qué puede hacer | Ruta |
|---|---|---|
| Usuario con sesión | Ver sus avisos, del más reciente al más antiguo | `/notificaciones/` |
| Usuario con sesión | Marcar un aviso como leído y saltar a su destino | `/notificaciones/<id>/leida/` |
| Usuario con sesión | Ver en el encabezado cuántos avisos le quedan sin leer | (campana de la barra superior) |

## Clases (`models.py`)

- **`Notificacion`**: un aviso dirigido a un usuario concreto. Tiene `destinatario`,
  `tipo`, `titulo`, `mensaje`, `url`, `leida` y `creada_en`.
  - `Tipo`: horario, conflicto, disponibilidad y matrícula.
  - `marcar_leida()` cambia el estado sin tocar el resto de los campos.

## Patrones de diseño

| Patrón | Dónde | Para qué |
|---|---|---|
| **Observer** | `patrones/observer.py` | `Sujeto` publica un `Evento` a sus observadores; `ObservadorNotificacion` lo convierte en filas de `Notificacion` |
| **Bus de eventos** (Observer ya conectado) | `eventos.py` | `publicar(Evento(...))` notifica al observador suscripto y devuelve cuántos avisos se crearon |
| **Value Object** | `patrones/observer.py` (`Evento`) | Un hecho del dominio inmutable: tipo, título, mensaje, url y destinatarios |

## Principios SOLID

- **S**: el modelo guarda el estado, `selectors.py` lee la bandeja y las vistas solo
  coordinan. Quién genera los avisos no está aquí, sino en el módulo que cambia el
  horario.
- **O**: un observador nuevo (por ejemplo, enviar un correo) se suscribe al bus sin
  modificar a quien publica el evento.
- **L**: cualquier `Observador` puede entrar en `Sujeto`, porque solo se le exige
  `actualizar(evento)`.
- **I**: `Observador` declara un único método.
- **D**: los módulos publican eventos; no crean notificaciones ni conocen la clase
  `Notificacion`.

## Reglas importantes

- Un aviso pertenece **siempre a un usuario**: la bandeja se consulta filtrando por
  el usuario de la sesión, y un aviso ajeno responde 404.
- Los destinatarios repetidos se **deduplican por `pk`** antes de crear los avisos,
  así un evento no deja dos filas iguales.
- Marcar como leída redirige al destino del aviso **solo si es del mismo host**; si
  la url está vacía o no es válida, vuelve a la bandeja.
- Los avisos actuales los genera `apps.horarios` al publicar un horario y al mover
  una sesión. Cargar la demo (`cargar_demo`) también deja el aviso de publicación.

## Pruebas

```
python manage.py test apps.notificaciones
```
