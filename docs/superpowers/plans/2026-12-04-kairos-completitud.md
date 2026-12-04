# Kairós — Completitud de módulos, paneles por rol y patrones: Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cerrar los huecos de los cinco módulos de `apps/` frente a la tabla del curso: autenticación por rol, paneles de administrador/docente/estudiante desde las imágenes de `docs/`, notificaciones con Observer, consola de conflictos resoluble, horarios consultables y datos de prueba, dejando los ocho patrones en carpetas dedicadas.

**Architecture:** Dos oleadas. Oleada 1 añade la capa funcional (app `notificaciones`, vistas de `usuarios`, `panel` por rol, `horarios` consultable, `conflictos` operable) reutilizando las Facades, factorías y builders existentes y añadiendo Mediator y Observer ya en `patrones/`. Oleada 2 mueve los patrones existentes a `apps/<app>/patrones/` dejando módulos de re-exportación en las rutas antiguas, y añade State.

**Tech Stack:** Django 5.2.19, Python 3.14, SQLite, plantillas Django y CSS propio con los tokens de `static/css/base.css`. Sin dependencias nuevas.

**Spec:** `docs/superpowers/specs/2026-12-04-kairos-completitud-design.md`

## Global Constraints

- Django `==5.2.19`, `AUTH_USER_MODEL = 'usuarios.Usuario'`, `LANGUAGE_CODE = 'es-ec'`. No añadir dependencias.
- Ejecutar tests con `.venv/Scripts/python.exe -m django test apps --settings=config.settings`.
- TDD: el test se escribe y se ve fallar antes de implementar. Nunca se debilita una aserción para que pase.
- **No modificar** los 25 tests existentes de `apps/recursos/tests.py` y `apps/conflictos/tests.py`.
- Nombres de URL **globales** (sin namespace) para paneles: `panel_administrador`, `panel_docente`, `panel_estudiante`. Los definen `apps/usuarios/factories/*.py`.
- Nombres de URL con namespace para el resto: `usuarios:*`, `horarios:*`, `conflictos:*`, `notificaciones:*`, `recursos:*`.
- Todo el texto visible en español (es-EC), tuteo neutro como el resto del proyecto.
- Las vistas no contienen lógica de dominio: llaman a Facades y servicios.
- Tras cada tarea: suite completa en verde y un commit.

## Review Focus

Estas son las entradas que el spec no fija y que más probablemente rompan a una persona real. Cada una tiene su test en la tarea indicada:

1. **Usuario autenticado sin perfil especializado** (un `superusuario` creado con `createsuperuser` es `Usuario`, no `Docente`): los paneles deben redirigir con un mensaje, nunca lanzar `AttributeError`. → Tarea 3, `test_panel_rechaza_usuario_sin_perfil`.
2. **Estudiante sin grupo en el periodo activo**: su panel debe mostrar un estado vacío, no reventar. → Tarea 6, `test_panel_estudiante_sin_grupo_muestra_vacio`.
3. **Sesión cuya `aula` es texto libre que no existe en el catálogo** (`"101"` sin `Aula`): rejilla y mediador no deben lanzar `DoesNotExist`. → Tarea 10, `test_mover_sesion_con_aula_fuera_del_catalogo_no_falla`.
4. **Sesión fuera de la rejilla** (21:00–23:00 o sábado): debe seguir contándose en el total y no perderse en silencio. → Tarea 8, `test_matriz_incluye_sesion_fuera_de_franja`.
5. **Docente sin disponibilidad declarada**: programarle no debe bloquearse; "sin datos" no es "no disponible". → Tarea 10, `test_movimiento_sin_disponibilidad_declarada_se_permite`.

---

# Oleada 1 — Producto

## Task 1: App `notificaciones` con patrón Observer

**Files:**
- Create: `apps/notificaciones/__init__.py`
- Create: `apps/notificaciones/apps.py`
- Create: `apps/notificaciones/models.py`
- Create: `apps/notificaciones/migrations/__init__.py`
- Create: `apps/notificaciones/patrones/__init__.py`
- Create: `apps/notificaciones/patrones/observer.py`
- Create: `apps/notificaciones/eventos.py`
- Create: `apps/notificaciones/selectors.py`
- Create: `apps/notificaciones/views.py`
- Create: `apps/notificaciones/urls.py`
- Create: `apps/notificaciones/tests.py`
- Create: `templates/notificaciones/bandeja.html`
- Modify: `config/settings.py` (`INSTALLED_APPS`)
- Modify: `config/urls.py`

**Interfaces:**
- Consumes: `django.conf.settings.AUTH_USER_MODEL`.
- Produces:
  - `apps.notificaciones.models.Notificacion` con campos `destinatario`, `tipo`, `titulo`, `mensaje`, `url`, `leida`, `creada_en` y método `marcar_leida()`.
  - `Notificacion.Tipo` = `HORARIO="horario"`, `CONFLICTO="conflicto"`, `DISPONIBILIDAD="disponibilidad"`, `MATRICULA="matricula"`.
  - `apps.notificaciones.patrones.observer.Evento(tipo: str, titulo: str, mensaje: str = "", url: str = "", destinatarios: tuple = ())` (frozen dataclass).
  - `Observador.actualizar(evento: Evento) -> int`, `Sujeto.suscribir(o) -> None`, `Sujeto.desuscribir(o) -> None`, `Sujeto.notificar(evento) -> int`.
  - `ObservadorNotificacion()` que crea una fila por destinatario distinto.
  - `apps.notificaciones.eventos.publicar(evento: Evento) -> int` y el `bus` ya suscrito.
  - `apps.notificaciones.selectors.bandeja(usuario)`, `no_leidas(usuario) -> int`.

- [ ] **Step 1: Escribir los tests en rojo**

En `apps/notificaciones/tests.py`:

```python
class ObserverTest(TestCase):
    def setUp(self):
        self.ana = Usuario.objects.create_user(username="ana")
        self.luis = Usuario.objects.create_user(username="luis")

    def test_publicar_crea_una_notificacion_por_destinatario(self):
        total = publicar(Evento(tipo="horario", titulo="Horario publicado",
                                destinatarios=(self.ana, self.luis)))
        self.assertEqual(total, 2)
        self.assertEqual(Notificacion.objects.filter(leida=False).count(), 2)

    def test_destinatarios_duplicados_se_colapsan(self):
        publicar(Evento(tipo="conflicto", titulo="Cruce",
                        destinatarios=(self.ana, self.ana)))
        self.assertEqual(Notificacion.objects.filter(destinatario=self.ana).count(), 1)

    def test_evento_sin_destinatarios_no_crea_nada(self):
        self.assertEqual(publicar(Evento(tipo="horario", titulo="x")), 0)

    def test_marcar_leida(self):
        publicar(Evento(tipo="horario", titulo="x", destinatarios=(self.ana,)))
        n = Notificacion.objects.get()
        n.marcar_leida()
        self.assertTrue(Notificacion.objects.get(pk=n.pk).leida)

    def test_bandeja_solo_del_usuario(self):
        publicar(Evento(tipo="horario", titulo="a", destinatarios=(self.ana,)))
        publicar(Evento(tipo="horario", titulo="b", destinatarios=(self.luis,)))
        self.assertEqual([n.titulo for n in bandeja(self.ana)], ["a"])

class BandejaVistaTest(TestCase):
    def test_requiere_login(self):
        self.assertEqual(self.client.get(reverse("notificaciones:bandeja")).status_code, 302)

    def test_muestra_las_del_usuario(self):
        usuario = Usuario.objects.create_user(username="ana", password="x")
        publicar(Evento(tipo="horario", titulo="Publicado", destinatarios=(usuario,)))
        self.client.force_login(usuario)
        respuesta = self.client.get(reverse("notificaciones:bandeja"))
        self.assertContains(respuesta, "Publicado")
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.notificaciones --settings=config.settings`
Expected: FAIL con `ModuleNotFoundError: No module named 'apps.notificaciones'`.

- [ ] **Step 3: Implementar modelo, Observer y vistas**

`Notificacion` con `destinatario = ForeignKey(settings.AUTH_USER_MODEL, on_delete=CASCADE, related_name="notificaciones")`, `tipo` con `choices=Tipo.choices`, `Meta.ordering = ["-creada_en", "-pk"]` y:

```python
def marcar_leida(self):
    if not self.leida:
        self.leida = True
        self.save(update_fields=["leida"])
```

`observer.py` con `Evento`, `Observador(ABC)`, `Sujeto` (lista privada, `notificar` suma los enteros devueltos por cada observador), y `ObservadorNotificacion` que deduplica por `pk` antes de `bulk_create`. `eventos.py` crea `bus = Sujeto()`, lo suscribe y expone `publicar()`. `selectors.py` filtra por `destinatario=usuario`. Vistas `bandeja_view` (`@login_required`) y `marcar_leida_view` (`@require_POST`).

Registrar `apps.notificaciones` en `INSTALLED_APPS` y montar `path("notificaciones/", include("apps.notificaciones.urls"))` en `config/urls.py`.

- [ ] **Step 4: Verificar que pasa y crear migración**

Run: `.venv/Scripts/python.exe -m django test apps.notificaciones --settings=config.settings`
Expected: PASS (7 tests). Luego `.venv/Scripts/python.exe manage.py makemigrations notificaciones` y confirmar `0001_initial.py`.

- [ ] **Step 5: Commit**

```bash
git add apps/notificaciones config templates/notificaciones
git commit -m "feat(notificaciones): módulo de notificaciones con patrón Observer"
```

---

## Task 2: Esqueleto del panel, componentes y CSS

**Files:**
- Create: `apps/panel/views/__init__.py`
- Create: `apps/panel/views/inicio.py`
- Create: `apps/panel/views/administrador.py`
- Create: `apps/panel/views/docente.py`
- Create: `apps/panel/views/estudiante.py`
- Modify: `apps/panel/views.py` → se elimina (Django no admite `views.py` y `views/` a la vez; mover su contenido a `views/inicio.py`)
- Modify: `apps/panel/urls.py`
- Create: `templates/components/_shell.html`
- Create: `templates/components/_sidebar.html`
- Create: `templates/components/_topbar.html`
- Create: `templates/components/_metrica.html`
- Create: `templates/components/_campana.html`
- Create: `templates/components/_vacio.html`
- Create: `templates/panel/administrador.html`
- Create: `templates/panel/docente.html`
- Create: `templates/panel/estudiante.html`
- Create: `static/css/panel.css`
- Modify: `config/settings.py` (`LOGIN_URL`)
- Modify: `templates/base.html` (incluir `panel.css` y bloque de campana)

**Interfaces:**
- Consumes: `apps.notificaciones.selectors.no_leidas`.
- Produces: vistas `panel_administrador_view`, `panel_docente_view`, `panel_estudiante_view`, `inicio_view`; nombres de URL `panel_administrador`, `panel_docente`, `panel_estudiante`, `inicio`.
- `_metrica.html` acepta en el contexto: `etiqueta`, `valor`, `detalle`, `tono` (`""`, `"exito"`, `"aviso"`, `"alerta"`).
- `_sidebar.html` acepta `seccion` (una de `"horarios"`, `"recursos"`, `"conflictos"`, `"disponibilidad"`, `"inscripcion"`) y `rol`.

- [ ] **Step 1: Escribir el test en rojo**

En `apps/panel/tests.py`:

```python
class RutasPanelTest(TestCase):
    def test_panel_administrador_existe(self):
        self.client.force_login(Administrador.objects.create_user(
            username="admin", password="x"))
        self.assertEqual(self.client.get(reverse("panel_administrador")).status_code, 200)

    def test_panel_docente_existe(self):
        self.client.force_login(Docente.objects.create_user(username="doc", password="x"))
        self.assertEqual(self.client.get(reverse("panel_docente")).status_code, 200)

    def test_panel_estudiante_existe(self):
        self.client.force_login(Estudiante.objects.create_user(username="est", password="x"))
        self.assertEqual(self.client.get(reverse("panel_estudiante")).status_code, 200)

    def test_panel_anonimo_redirige_al_login(self):
        respuesta = self.client.get(reverse("panel_estudiante"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn("/usuarios/login/", respuesta["Location"])
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.panel --settings=config.settings`
Expected: FAIL con `NoReverseMatch: Reverse for 'panel_administrador' not found`.

- [ ] **Step 3: Crear la estructura**

Convertir `apps/panel/views.py` en el paquete `apps/panel/views/` (renombrar el archivo a `views/inicio.py`, ajustar `Inicio` → `inicio_view` y re-exportar en `views/__init__.py`). Cada panel renderiza su plantilla con `@login_required` y contexto mínimo (`{"periodo": None}`); los datos reales llegan en las tareas 5–7.

`urls.py`:

```python
urlpatterns = [
    path("", views.inicio_view, name="inicio"),
    path("panel/administrador/", views.panel_administrador_view, name="panel_administrador"),
    path("panel/docente/", views.panel_docente_view, name="panel_docente"),
    path("panel/estudiante/", views.panel_estudiante_view, name="panel_estudiante"),
]
```

Añadir `LOGIN_URL = "usuarios:login"`, `LOGIN_REDIRECT_URL = "inicio"`, `LOGOUT_REDIRECT_URL = "inicio"` en `config/settings.py`.

Componentes: `_shell.html` define `{% block lateral %}`, `{% block superior %}`, `{% block panel %}` sobre una rejilla de dos columnas; `_sidebar.html` pinta las seis secciones con `aria-current`; `_topbar.html` muestra periodo y campana; `_metrica.html` una tarjeta con icono opcional. `panel.css` usa solo variables ya definidas en `base.css` (`--primary`, `--surface`, `--space-*`, `--radius-*`, `--status-*`).

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps.panel --settings=config.settings`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/panel config templates static/css/panel.css templates/base.html
git commit -m "feat(panel): esqueleto de paneles por rol, componentes reutilizables y estilos"
```

---

## Task 3: Registro, login, logout y guardas por rol

**Files:**
- Create: `apps/usuarios/forms.py`
- Create: `apps/usuarios/decoradores.py`
- Create: `apps/usuarios/services/panel.py`
- Modify: `apps/usuarios/views.py`
- Modify: `apps/usuarios/urls.py`
- Modify: `apps/panel/views/administrador.py`, `docente.py`, `estudiante.py` (aplicar `@rol_requerido`)
- Create: `templates/usuarios/login.html`
- Create: `templates/usuarios/registro.html`
- Modify: `apps/usuarios/tests.py`

**Interfaces:**
- Consumes: `AccesoFacade` (`apps.usuarios.services.acceso`), `obtener_factory`.
- Produces:
  - `RegistroForm` (`rol`, `username`, `email`, `password1`, `password2`), `LoginForm` (`identificador`, `password`, `metodo`).
  - `apps.usuarios.decoradores.rol_requerido(*roles)` y `usuario_actual(request)`.
  - `apps.usuarios.services.panel.panel_de(usuario) -> str`.
  - Nombres de URL `usuarios:login`, `usuarios:logout`, `usuarios:registro`.

- [ ] **Step 1: Escribir los tests en rojo**

```python
class AccesoTest(TestCase):
    def test_login_redirige_al_panel_del_rol(self):
        casos = [("admin", Administrador, "panel_administrador"),
                 ("doc", Docente, "panel_docente"),
                 ("est", Estudiante, "panel_estudiante")]
        for nombre, clase, destino in casos:
            with self.subTest(rol=nombre):
                clase.objects.create_user(username=nombre, password="secreta123")
                respuesta = self.client.post(reverse("usuarios:login"),
                    {"identificador": nombre, "password": "secreta123", "metodo": "password"})
                self.assertRedirects(respuesta, reverse(destino))

    def test_login_con_password_incorrecta_muestra_error(self):
        Estudiante.objects.create_user(username="est", password="secreta123")
        respuesta = self.client.post(reverse("usuarios:login"),
            {"identificador": "est", "password": "mal", "metodo": "password"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Credenciales inválidas")

    def test_registro_crea_un_estudiante(self):
        respuesta = self.client.post(reverse("usuarios:registro"), {
            "rol": "estudiante", "username": "nuevo", "email": "nuevo@uleam.edu.ec",
            "password1": "secreta123", "password2": "secreta123"})
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(Estudiante.objects.filter(username="nuevo").exists())

    def test_registro_con_passwords_distintas_no_crea(self):
        self.client.post(reverse("usuarios:registro"), {
            "rol": "estudiante", "username": "nuevo",
            "password1": "secreta123", "password2": "otra123"})
        self.assertFalse(Usuario.objects.filter(username="nuevo").exists())

    def test_logout_cierra_la_sesion(self):
        usuario = Estudiante.objects.create_user(username="est", password="secreta123")
        self.client.force_login(usuario)
        self.client.post(reverse("usuarios:logout"))
        self.assertEqual(self.client.get(reverse("panel_estudiante")).status_code, 302)

class GuardaRolTest(TestCase):
    def test_rol_requerido_bloquea_a_otro_rol(self):
        vista = rol_requerido("administrador")(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/")
        request.user = Docente.objects.create_user(username="doc")
        request._messages = FallbackStorage(request)
        self.assertEqual(vista(request).status_code, 302)

    def test_rol_requerido_deja_pasar_al_rol_correcto(self):
        vista = rol_requerido("administrador")(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/")
        request.user = Administrador.objects.create_user(username="admin")
        self.assertEqual(vista(request).content, b"ok")

    def test_panel_rechaza_usuario_sin_perfil(self):
        # Review Focus 1: un superusuario es Usuario puro, sin perfil especializado.
        self.client.force_login(Usuario.objects.create_superuser(
            username="root", password="x", email="root@uleam.edu.ec"))
        respuesta = self.client.get(reverse("panel_docente"))
        self.assertEqual(respuesta.status_code, 302)
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.usuarios --settings=config.settings`
Expected: FAIL con `NoReverseMatch: Reverse for 'usuarios:login' not found`.

- [ ] **Step 3: Implementar**

`rol_requerido(*roles)`: `@login_required` + comparar `usuario_actual(request).rol`; si el usuario no tiene perfil especializado (`especializado()` devuelve el propio `Usuario` con rol fuera de la lista) redirige a `inicio` con `messages.error`. En las tres vistas de panel aplicarlo con su rol.

`panel_de(usuario)`: `return obtener_factory(usuario.rol).crear_panel().url_name`.

`LoginForm.clean()`: no valida credenciales; la vista llama `AccesoFacade().iniciar_sesion(..., metodo=..., request=request)` y captura `AccesoError` añadiendo el mensaje al formulario. El registro usa `AccesoFacade().registrar_usuario(rol, username, password, email=email)` y redirige a `usuarios:login` con `messages.success`.

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps.usuarios --settings=config.settings`
Expected: PASS (10 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/usuarios apps/panel templates/usuarios config
git commit -m "feat(usuarios): registro, login, logout y guardas de acceso por rol"
```

---

## Task 4: Disponibilidad del docente (vistas) y notificación a administradores

**Files:**
- Modify: `apps/usuarios/views.py`
- Modify: `apps/usuarios/urls.py`
- Create: `templates/usuarios/disponibilidad.html`
- Modify: `apps/usuarios/tests.py`

**Interfaces:**
- Consumes: `DisponibilidadBuilder`, `DisponibilidadInvalida` (`apps.usuarios.builders`), `publicar`/`Evento`.
- Produces: `disponibilidad_view` (GET lista + POST declara), `eliminar_disponibilidad_view`; URLs `usuarios:disponibilidad`, `usuarios:eliminar_disponibilidad`.

- [ ] **Step 1: Escribir los tests en rojo**

```python
class DisponibilidadTest(TestCase):
    def setUp(self):
        self.docente = Docente.objects.create_user(username="doc", password="secreta123")
        self.client.force_login(self.docente)

    def test_declarar_franja_la_crea_y_notifica(self):
        respuesta = self.client.post(reverse("usuarios:disponibilidad"),
            {"dia": 1, "hora_inicio": "07:00", "hora_fin": "10:00"})
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(self.docente.disponibilidades.count(), 1)
        self.assertTrue(Notificacion.objects.filter(tipo="disponibilidad").exists())

    def test_franja_solapada_no_se_crea(self):
        self.docente.agregar_disponibilidad(1, time(7), time(10))
        respuesta = self.client.post(reverse("usuarios:disponibilidad"),
            {"dia": 1, "hora_inicio": "09:00", "hora_fin": "11:00"}, follow=True)
        self.assertEqual(self.docente.disponibilidades.count(), 1)
        self.assertContains(respuesta, "solapa")

    def test_eliminar_franja(self):
        franja = self.docente.agregar_disponibilidad(2, time(8), time(10))
        self.client.post(reverse("usuarios:eliminar_disponibilidad", args=[franja.pk]))
        self.assertFalse(self.docente.disponibilidades.exists())

    def test_estudiante_no_puede_declarar(self):
        self.client.force_login(Estudiante.objects.create_user(username="est"))
        self.assertEqual(self.client.get(reverse("usuarios:disponibilidad")).status_code, 302)
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.usuarios.DisponibilidadTest --settings=config.settings`
Expected: FAIL con `NoReverseMatch`.

- [ ] **Step 3: Implementar**

La vista (`@rol_requerido("docente")`) arma `DisponibilidadBuilder(docente).dia(dia).franja(inicio, fin).build()` en `try/except DisponibilidadInvalida`, vuelca el error a `messages.error` y, si guardó, publica:

```python
publicar(Evento(
    tipo=Notificacion.Tipo.DISPONIBILIDAD,
    titulo="Nueva disponibilidad declarada",
    mensaje=f"{docente.get_full_name() or docente.username} declaró {dia} {inicio}-{fin}.",
    url=reverse("panel_administrador"),
    destinatarios=tuple(Administrador.objects.filter(estado=Usuario.Estado.ACTIVA)),
))
```

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps.usuarios --settings=config.settings`
Expected: PASS (14 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/usuarios templates/usuarios
git commit -m "feat(usuarios): panel de disponibilidad del docente con validación por Builder"
```

---

## Task 5: Panel del docente

**Files:**
- Modify: `apps/panel/views/docente.py`
- Create: `templates/components/_rejilla_semanal.html`
- Create: `templates/components/_bloque_sesion.html`
- Create: `apps/panel/presentacion.py`
- Create: `apps/horarios/presentacion.py`
- Modify: `templates/panel/docente.html`
- Modify: `apps/panel/tests.py`

**Interfaces:**
- Consumes: `horarios.consultar("profesor", username)`, `DisponibilidadDocente`, `apps.horarios.presentacion.matriz`.
- Produces:
  - `apps.horarios.presentacion.FRANJAS` (lista de tuplas `(time, time)` cada 2 h de 07:00 a 21:00) y `matriz(sesiones) -> list[dict]` con forma `[{"etiqueta": "07:00 - 09:00", "celdas": [{"dia": 1, "sesiones": [...]}, ...]}]`.
  - `apps.panel.presentacion.resumen_docente(docente, periodo=None) -> dict` con claves `horas_asignadas`, `horas_preferentes`, `materias`, `grupos`, `conflictos`, `espacios`.
  - `_rejilla_semanal.html` acepta `matriz` (salida de `matriz()`).

- [ ] **Step 1: Escribir los tests en rojo**

```python
class PanelDocenteTest(TestCase):
    def test_resumen_cuenta_horas_y_materias(self):
        # docente con 2 sesiones de 2 h en el mismo horario publicado, 1 materia
        resumen = resumen_docente(docente)
        self.assertEqual(resumen["horas_asignadas"], 4)
        self.assertEqual(resumen["materias"], 1)
        self.assertEqual(resumen["espacios"], 1)

    def test_horas_preferentes_suma_la_disponibilidad(self):
        docente.agregar_disponibilidad(1, time(7), time(13))
        self.assertEqual(resumen_docente(docente)["horas_preferentes"], 6)

    def test_panel_muestra_su_materia(self):
        respuesta = self.client.get(reverse("panel_docente"))
        self.assertContains(respuesta, "Sistemas Distribuidos")
        self.assertNotContains(respuesta, "Compiladores")

class MatrizTest(TestCase):
    def test_ubica_la_sesion_en_su_franja_y_dia(self):
        fila = matriz([sesion_lunes_08_10])[0]
        self.assertEqual(fila["etiqueta"], "07:00 - 09:00")
        self.assertEqual(len(fila["celdas"][0]["sesiones"]), 1)

    def test_matriz_incluye_sesion_fuera_de_franja(self):
        # Review Focus 4: 21:00-23:00 no puede desaparecer del total.
        filas = matriz([sesion_nocturna])
        self.assertIn("21:00 - 23:00", [f["etiqueta"] for f in filas])
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.panel --settings=config.settings`
Expected: FAIL con `ImportError: cannot import name 'matriz'`.

- [ ] **Step 3: Implementar**

`matriz()` agrupa por día 1–6 y franja de 2 h; toda sesión que no encaje en `FRANJAS` se coloca en una franja extra calculada con su propia hora de inicio, de modo que nada se pierde. Las celdas con más de una sesión exponen `conflicto=True` para que `_bloque_sesion.html` use `bloque--conflicto`.

`resumen_docente()` suma duraciones con `datetime.combine`, cuenta materias y aulas distintas de sus sesiones publicadas, y cuenta conflictos pendientes que toquen sus sesiones vía `ConflictosFacade.consultar(sesion=...)`.

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps.panel --settings=config.settings`
Expected: PASS (9 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/panel apps/horarios templates
git commit -m "feat(panel): panel del docente con métricas y rejilla semanal"
```

---

## Task 6: Panel del estudiante

**Files:**
- Modify: `apps/panel/views/estudiante.py`
- Modify: `apps/panel/presentacion.py`
- Modify: `templates/panel/estudiante.html`
- Modify: `apps/panel/tests.py`

**Interfaces:**
- Consumes: `apps.recursos.selectors.grupos_de`, `apps.horarios.selectors.por_estudiante`, `apps.horarios.presentacion.matriz`.
- Produces: `resumen_estudiante(estudiante, periodo=None) -> dict` con `creditos`, `creditos_max`, `paralelo`, `carrera`, `cruces`, `espacios`, `grupos`.

- [ ] **Step 1: Escribir los tests en rojo**

```python
class PanelEstudianteTest(TestCase):
    def test_resumen_suma_creditos_de_sus_materias(self):
        # grupo 6A con 2 materias de 4 y 3 créditos -> 7
        self.assertEqual(resumen_estudiante(estudiante)["creditos"], 7)

    def test_panel_muestra_las_sesiones_de_su_grupo(self):
        self.client.force_login(estudiante)
        respuesta = self.client.get(reverse("panel_estudiante"))
        self.assertContains(respuesta, "Sistemas Distribuidos")

    def test_panel_estudiante_sin_grupo_muestra_vacio(self):
        # Review Focus 2
        self.client.force_login(Estudiante.objects.create_user(username="solo"))
        respuesta = self.client.get(reverse("panel_estudiante"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Aún no tienes un grupo")
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.panel --settings=config.settings`
Expected: FAIL con `AttributeError: 'NoneType' object has no attribute 'materias'` o `ImportError`.

- [ ] **Step 3: Implementar**

`creditos_max = 24`. `creditos` = suma de `horas_semanales` de las materias del grupo (el dominio no tiene campo de créditos; se usa horas semanales y se etiqueta "créditos/horas" en la plantilla). Si `grupos` está vacío, el contexto lleva `grupo=None` y la plantilla renderiza `_vacio.html` con el texto "Aún no tienes un grupo asignado en este periodo.".

La tarjeta "Inscripción" de la imagen reutiliza lo que ya existe en `recursos`: el panel enlaza a `recursos:grupo_detalle` del grupo del estudiante y lista `selectors.materias_disponibles(grupo)`, de modo que la inscripción se hace por la vista ya probada (`recursos.inscribir_grupo`) en lugar de duplicar el formulario.

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps.panel --settings=config.settings`
Expected: PASS (12 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/panel templates/panel
git commit -m "feat(panel): panel del estudiante con créditos, paralelo y horario propio"
```

---

## Task 7: Panel del administrador y centro de conflictos

**Files:**
- Modify: `apps/panel/views/administrador.py`
- Modify: `apps/panel/presentacion.py`
- Create: `templates/components/_tarjeta_conflicto.html`
- Create: `templates/panel/_lista_conflictos.html`
- Modify: `templates/panel/administrador.html`
- Modify: `apps/panel/tests.py`

**Interfaces:**
- Consumes: `apps.recursos.selectors.resumen`, `ConflictosFacade.consultar`, `apps.horarios.selectors`.
- Produces: `resumen_administrador(periodo=None) -> dict` con `sesiones`, `conflictos_por_tipo`, `aulas_teoricas`, `aulas_teoricas_total`, `laboratorios`, `laboratorios_total`; y `conflictos_abiertos(periodo=None) -> list[dict]` con `{"conflicto", "prioridad", "sugerencia"}` (la prioridad llega de la Tarea 11; hasta entonces `"media"`).

- [ ] **Step 1: Escribir los tests en rojo**

```python
class PanelAdministradorTest(TestCase):
    def test_resumen_cuenta_sesiones_del_periodo(self):
        self.assertEqual(resumen_administrador("2026-2")["sesiones"], 3)

    def test_resumen_separa_teoricas_de_laboratorios(self):
        self.assertEqual(resumen_administrador()["aulas_teoricas_total"], 2)
        self.assertEqual(resumen_administrador()["laboratorios_total"], 1)

    def test_panel_lista_conflictos_pendientes(self):
        self.client.force_login(admin)
        respuesta = self.client.get(reverse("panel_administrador"))
        self.assertContains(respuesta, "Cruces detectados")

    def test_panel_administrador_prohibe_a_estudiante(self):
        self.client.force_login(estudiante)
        self.assertEqual(self.client.get(reverse("panel_administrador")).status_code, 302)
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.panel --settings=config.settings`
Expected: FAIL con `ImportError: cannot import name 'resumen_administrador'`.

- [ ] **Step 3: Implementar**

`resumen_administrador` cuenta `SesionClase` del periodo, agrupa `Conflicto` pendientes por tipo y cuenta aulas activas por tipo. `conflictos_abiertos` devuelve como máximo 6, ordenados por prioridad. La plantilla pinta cuatro métricas (sesiones, conflictos, aulas teóricas usadas/total, laboratorios usados/total) y la rejilla semanal del horario más reciente del periodo.

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps.panel --settings=config.settings`
Expected: PASS (16 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/panel templates
git commit -m "feat(panel): consola del administrador con métricas y centro de conflictos"
```

---

## Task 8: Horarios — corregir `por_estudiante`, listado y rejilla

**Files:**
- Modify: `apps/horarios/selectors.py`
- Modify: `apps/horarios/views.py`
- Modify: `apps/horarios/urls.py`
- Create: `templates/horarios/lista.html`
- Create: `templates/horarios/rejilla.html`
- Modify: `apps/horarios/tests.py`

**Interfaces:**
- Consumes: `apps.horarios.presentacion.matriz`, `apps.recursos.selectors.periodos`.
- Produces: `selectors.por_estudiante(estudiante)`, `selectors.listado(periodo=None)`; vistas `lista_view`, `rejilla_view`; URLs `horarios:lista` (`/horarios/`), `horarios:rejilla` (`/horarios/<pk>/rejilla/`).

- [ ] **Step 1: Escribir los tests en rojo**

```python
class SelectoresTest(TestCase):
    def test_por_estudiante_devuelve_las_sesiones_de_su_grupo(self):
        sesiones = por_estudiante(self.estudiante)   # grupo 3A
        self.assertEqual(sesiones.count(), 2)

    def test_por_estudiante_sin_grupo_no_falla(self):
        self.assertEqual(por_estudiante(sin_grupo).count(), 0)

class VistasHorarioTest(TestCase):
    def test_lista_carga(self):
        self.assertEqual(self.client.get(reverse("horarios:lista")).status_code, 200)

    def test_rejilla_muestra_materias(self):
        respuesta = self.client.get(reverse("horarios:rejilla", args=[self.horario.pk]))
        self.assertContains(respuesta, "Programación OO")
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.horarios --settings=config.settings`
Expected: FAIL con `AttributeError: 'Estudiante' object has no attribute 'grupo'`.

- [ ] **Step 3: Implementar**

```python
def por_estudiante(estudiante):
    codigos = list(estudiante.grupos.values_list("codigo", flat=True))
    return _publicadas().filter(grupo__in=codigos)
```

`grupo` es texto, pero `GrupoEstudiante.codigo` es `f"{semestre}{paralelo}"`, exactamente lo que guardan las sesiones, de modo que la comparación es fiable. Añadir `selectors.listado(periodo)` que devuelve `Horario` con `Count("sesiones")`. Las dos vistas usan `_rejilla_semanal.html`.

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps.horarios --settings=config.settings`
Expected: PASS (6 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/horarios templates/horarios
git commit -m "fix(horarios): consulta por estudiante y vistas de listado y rejilla"
```

---

## Task 9: Horarios — consultas por aula, docente, grupo y estudiante

**Files:**
- Modify: `apps/horarios/selectors.py`
- Modify: `apps/horarios/facade.py`
- Modify: `apps/horarios/views.py`
- Modify: `apps/horarios/urls.py`
- Modify: `templates/horarios/consulta.html`
- Modify: `apps/horarios/tests.py`

**Interfaces:**
- Consumes: selectors de la tarea anterior.
- Produces: `selectors.por_profesor(valor)` que acepta id o username; `HorarioFacade.consultar(tipo, valor)` acepta `"aula"`, `"profesor"`, `"grupo"`, `"estudiante"`; `consulta_view(request)` lee `?tipo=&valor=&periodo=`; URL `horarios:consulta` (`/horarios/consulta/`).

- [ ] **Step 1: Escribir los tests en rojo**

```python
class ConsultasTest(TestCase):
    def test_por_profesor_acepta_username(self):
        self.assertEqual(por_profesor("docente").count(), 2)

    def test_facade_consulta_estudiante(self):
        self.assertEqual(horarios.consultar("estudiante", self.estudiante).count(), 2)

    def test_facade_rechaza_tipo_desconocido(self):
        with self.assertRaises(ValueError):
            horarios.consultar("docentes", "x")

    def test_vista_consulta_filtra_por_grupo(self):
        respuesta = self.client.get(reverse("horarios:consulta"), {"tipo": "grupo", "valor": "3A"})
        self.assertContains(respuesta, "Programación OO")

    def test_vista_consulta_sin_parametros_muestra_formulario(self):
        self.assertEqual(self.client.get(reverse("horarios:consulta")).status_code, 200)
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.horarios --settings=config.settings`
Expected: FAIL — `por_profesor` devuelve 0 y la vista no acepta el parámetro `tipo`.

- [ ] **Step 3: Implementar**

```python
def por_profesor(valor):
    filtro = {"profesor_id": valor} if str(valor).isdigit() else {"profesor__username": valor}
    return _publicadas().filter(**filtro)
```

Agregar `"estudiante": selectors.por_estudiante` al mapa de `HorarioFacade.consultar`. La vista busca el estudiante por `username` o `pk` con `Estudiante.objects.filter(...).first()` y responde 404 con `Http404("Estudiante no encontrado")` si no existe. Sin `tipo`/`valor`, renderiza el formulario de filtros con los periodos disponibles.

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps.horarios --settings=config.settings`
Expected: PASS (11 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/horarios templates/horarios
git commit -m "feat(horarios): consulta unificada por aula, docente, grupo y estudiante"
```

---

## Task 10: Mediator de sesión y validación de disponibilidad y capacidad

**Files:**
- Create: `apps/horarios/patrones/__init__.py`
- Create: `apps/horarios/patrones/mediador_sesion.py`
- Modify: `apps/horarios/views.py`
- Modify: `apps/horarios/urls.py`
- Create: `templates/horarios/mover_sesion.html`
- Modify: `apps/horarios/tests.py`

**Interfaces:**
- Consumes: `apps.recursos.facade.recursos`, `apps.recursos.models.Aula`, `apps.conflictos.services.detectar_conflictos`, `HorarioEditable`.
- Produces:
  - `MediadorSesion(detector=None, catalogo=None)`.
  - `MediadorSesion.mover(sesion, *, dia=None, hora_inicio=None, hora_fin=None, aula=None, profesor=None) -> SesionClase`.
  - `MediadorSesion.alternativas(sesion) -> list[dict]` con `{"codigo", "descripcion", "capacidad", "libre"}`.
  - `MediadorSesion.docente_cubre(profesor, dia, inicio, fin) -> bool`.
  - Vista `mover_sesion_view` y URL `horarios:mover_sesion` (`/horarios/sesiones/<pk>/mover/`).

- [ ] **Step 1: Escribir los tests en rojo**

```python
class MediadorTest(TestCase):
    def test_mover_a_franja_libre_actualiza_la_sesion(self):
        sesion = MediadorSesion().mover(self.sesion, dia=2, hora_inicio=time(10), hora_fin=time(12))
        self.assertEqual((sesion.dia, sesion.hora_inicio), (2, time(10)))

    def test_mover_sobre_otra_sesion_falla(self):
        with self.assertRaises(ValidationError):
            MediadorSesion().mover(self.sesion, hora_inicio=time(9), hora_fin=time(11))

    def test_mover_fuera_de_disponibilidad_del_docente_falla(self):
        self.docente.agregar_disponibilidad(3, time(7), time(9))
        with self.assertRaises(ValidationError) as error:
            MediadorSesion().mover(self.sesion, dia=3, hora_inicio=time(15), hora_fin=time(17))
        self.assertIn("disponib", " ".join(error.exception.messages).lower())

    def test_movimiento_sin_disponibilidad_declarada_se_permite(self):
        # Review Focus 5
        MediadorSesion().mover(self.sesion, dia=2, hora_inicio=time(10), hora_fin=time(12))
        self.assertEqual(SesionClase.objects.get(pk=self.sesion.pk).dia, 2)

    def test_mover_a_aula_de_capacidad_insuficiente_falla(self):
        with self.assertRaises(ValidationError):
            MediadorSesion().mover(self.sesion, aula="LAB-CHICO")   # 10 equipos, grupo de 40

    def test_mover_a_aula_de_tipo_incorrecto_falla(self):
        with self.assertRaises(ValidationError):
            MediadorSesion().mover(self.sesion, aula="AULA-TEORICA")  # materia de laboratorio

    def test_mover_sesion_con_aula_fuera_del_catalogo_no_falla(self):
        # Review Focus 3
        sesion = SesionClase.objects.create(...aula="101"...)
        MediadorSesion().mover(sesion, dia=2)

    def test_alternativas_excluye_aulas_ocupadas(self):
        codigos = [a["codigo"] for a in MediadorSesion().alternativas(self.sesion)]
        self.assertNotIn("AULA-OCUPADA", codigos)

    def test_mover_horario_publicado_falla(self):
        self.horario.estado = Horario.Estado.PUBLICADO
        self.horario.save()
        with self.assertRaises(ValidationError):
            MediadorSesion().mover(self.sesion, dia=2)
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.horarios.MediadorTest --settings=config.settings`
Expected: FAIL con `ModuleNotFoundError: No module named 'apps.horarios.patrones'`.

- [ ] **Step 3: Implementar**

`mover()` resuelve valores por defecto desde la sesión, aplica `HorarioEditable` y horas coherentes, luego:

1. **Disponibilidad:** si `profesor.disponibilidades.exists()` y ninguna franja cubre `[inicio, fin)` ese día → `ValidationError("El docente no está disponible ...")`. Sin franjas declaradas se permite.
2. **Aula:** busca `Aula.objects.filter(codigo=aula).first()`; si no existe, se permite (el catálogo puede no cubrir el texto libre) y se registra en la `Notificacion` no. Si existe, exige `aula.admite(materia)` cuando la materia está en el catálogo y `aula.puede_recibir(grupo)` cuando el grupo está en el catálogo.
3. **Cruces:** `detectar_conflictos(horario, datos)` excluyendo la propia sesión; se reutiliza el detector inyectable.
4. Guarda con `save(update_fields=...)` y devuelve la sesión.

`alternativas()` devuelve aulas activas del tipo requerido con `puede_recibir` verdadero y sin otra sesión en el mismo día y rango.

La vista (`@rol_requerido("administrador")`) muestra el formulario y, en POST, llama `mover`; captura `ValidationError` con `" ".join(error.messages)` (nunca `error.message`).

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps.horarios --settings=config.settings`
Expected: PASS (20 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/horarios templates/horarios
git commit -m "feat(horarios): mediator de sesión con disponibilidad, capacidad y cruces"
```

---

## Task 11: Consola de conflictos con clasificación y resolución

**Files:**
- Create: `apps/conflictos/patrones/__init__.py`
- Create: `apps/conflictos/patrones/clasificacion.py`
- Modify: `apps/conflictos/views.py`
- Modify: `apps/conflictos/urls.py`
- Create: `templates/conflictos/lista.html`
- Create: `apps/conflictos/tests.py` (añadir clase; no tocar `ConflictosTest`)
- Modify: `apps/panel/presentacion.py` (usar la prioridad real)

**Interfaces:**
- Consumes: `ConflictosFacade`, `MediadorSesion.alternativas`.
- Produces:
  - `ClasificadorPrioridad(ABC).prioridad(conflicto) -> str` con valores `"alta"`, `"media"`, `"baja"`.
  - `PrioridadPorTipo()`: `docente`→`"alta"`, `grupo`→`"alta"`, `aula`→`"media"`, resto→`"baja"`; y `ordenar(conflictos) -> list` (prioridad y luego `fecha_deteccion` descendente).
  - Vistas `lista_view`, `resolver_view`, `revisar_view`; URLs `conflictos:lista`, `conflictos:resolver`, `conflictos:revisar`.

- [ ] **Step 1: Escribir los tests en rojo**

```python
class ClasificacionTest(TestCase):
    def test_prioridad_por_tipo(self):
        casos = [("docente", "alta"), ("grupo", "alta"), ("aula", "media")]
        for tipo, esperada in casos:
            with self.subTest(tipo=tipo):
                self.assertEqual(PrioridadPorTipo().prioridad(Conflicto(tipo=tipo)), esperada)

    def test_ordenar_pone_primero_las_altas(self):
        alta, media = Conflicto(tipo="docente"), Conflicto(tipo="aula")
        self.assertEqual(PrioridadPorTipo().ordenar([media, alta])[0].tipo, "docente")

class ConsolaTest(TestCase):
    def setUp(self):
        self.admin = Administrador.objects.create_user(username="admin", password="secreta123")
        self.client.force_login(self.admin)

    def test_lista_muestra_conflictos_pendientes(self):
        respuesta = self.client.get(reverse("conflictos:lista"))
        self.assertContains(respuesta, "Pendiente")

    def test_lista_filtra_por_tipo(self):
        respuesta = self.client.get(reverse("conflictos:lista"), {"tipo": "aula"})
        self.assertNotContains(respuesta, "Cruce de docente")

    def test_estudiante_no_entra(self):
        self.client.force_login(Estudiante.objects.create_user(username="est"))
        self.assertEqual(self.client.get(reverse("conflictos:lista")).status_code, 302)

    def test_resolver_sin_corregir_muestra_el_motivo(self):
        respuesta = self.client.post(reverse("conflictos:resolver", args=[conf.pk]), follow=True)
        self.assertContains(respuesta, "El conflicto todavía existe")

    def test_resolver_tras_mover_la_sesion(self):
        conf = Conflicto.objects.filter(tipo="aula").first()
        MediadorSesion().mover(conf.sesion_2, aula="OTRA")
        self.client.post(reverse("conflictos:resolver", args=[conf.pk]))
        self.assertEqual(Conflicto.objects.get(pk=conf.pk).estado, "resuelto")

    def test_revisar_registra_conflictos(self):
        self.client.post(reverse("conflictos:revisar", args=[self.horario.pk]))
        self.assertTrue(Conflicto.objects.exists())
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.conflictos --settings=config.settings`
Expected: FAIL con `NoReverseMatch: Reverse for 'conflictos:lista' not found`.

- [ ] **Step 3: Implementar**

`PrioridadPorTipo` con el mapa y `ordenar` usando el peso `{"alta": 0, "media": 1, "baja": 2}`. La vista lista arma filas `{"conflicto", "prioridad", "sugerencia", "alternativas"}` con `conflictos.sugerir(c)` y `MediadorSesion().alternativas(c.sesion_2)`; los tres POST usan `@rol_requerido("administrador")` y `" ".join(error.messages)`.

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps.conflictos --settings=config.settings`
Expected: PASS (15 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/conflictos apps/panel templates/conflictos
git commit -m "feat(conflictos): consola de resolución con clasificación por prioridad"
```

---

## Task 12: Comando de datos de prueba `cargar_demo`

**Files:**
- Create: `apps/panel/management/__init__.py`
- Create: `apps/panel/management/commands/__init__.py`
- Create: `apps/panel/management/commands/cargar_demo.py`
- Modify: `apps/panel/tests.py`

**Interfaces:**
- Consumes: las factorías de `apps.usuarios`, `DisponibilidadDirector`, `recursos.crear_aula`, `conflictos.revisar`, `publicar`.
- Produces: comando `manage.py cargar_demo` con `--periodo` (defecto `2026-1`), `--password` (defecto `kairos2026`), `--limpiar`.

- [ ] **Step 1: Escribir los tests en rojo**

```python
class CargarDemoTest(TestCase):
    def test_crea_los_tres_roles(self):
        call_command("cargar_demo", verbosity=0)
        self.assertTrue(Administrador.objects.exists())
        self.assertTrue(Docente.objects.exists())
        self.assertTrue(Estudiante.objects.exists())

    def test_es_idempotente(self):
        call_command("cargar_demo", verbosity=0)
        antes = (Usuario.objects.count(), SesionClase.objects.count(), Aula.objects.count())
        call_command("cargar_demo", verbosity=0)
        despues = (Usuario.objects.count(), SesionClase.objects.count(), Aula.objects.count())
        self.assertEqual(antes, despues)

    def test_crea_conflictos_pendientes_resolubles(self):
        call_command("cargar_demo", verbosity=0)
        self.assertGreater(Conflicto.objects.filter(estado="pendiente").count(), 0)

    def test_crea_notificaciones(self):
        call_command("cargar_demo", verbosity=0)
        self.assertTrue(Notificacion.objects.exists())

    def test_limpiar_reinicia_los_datos_del_demo(self):
        call_command("cargar_demo", verbosity=0)
        esperado = SesionClase.objects.count()
        SesionClase.objects.all().delete()
        call_command("cargar_demo", "--limpiar", verbosity=0)
        self.assertEqual(SesionClase.objects.count(), esperado)
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.panel.CargarDemoTest --settings=config.settings`
Expected: FAIL con `CommandError: Unknown command: 'cargar_demo'`.

- [ ] **Step 3: Implementar**

Datos (nombres tomados de las imágenes de `docs/` para que la demo coincida): admin `admin` / "Dr. Roberto Méndez" (cargo "Decano"); docentes `e.ramos` (Elena Ramos), `c.morales` (Carlos Morales), `g.paz` (Gabriela Piz), `f.ruiz` (Fernando Ruiz), `m.valenzuela` (Mateo Valenzuela); 12 estudiantes de sexto/séptimo semestre, carrera "Ingeniería en Sistemas"; materias Sistemas Distribuidos (4 h, laboratorio), Inteligencia Artificial (4 h, teórica), Arquitectura de Software (3 h, laboratorio), Redes y Telecomunicaciones (4 h, laboratorio), Seguridad Informática (3 h, laboratorio), Compiladores (4 h, teoría); aulas A-101, A-201, A-202, B-204 (teóricas) y C-101, C-102, R-101, R-201, L-302 (laboratorios con equipos); grupos 6A, 6B, 7A en el periodo; un `Horario` borrador con sesiones de lunes a viernes entre 07:00 y 19:00.

Todo con `get_or_create` por clave natural (`username`, `codigo`, `(periodo, semestre, paralelo)`, `(periodo, nombre)`). Las sesiones se insertan con `SesionClase.objects.get_or_create(horario=..., materia=..., grupo=..., dia=..., hora_inicio=...)`.

Al final: crea a propósito **un par de sesiones solapadas** (mismo docente, misma franja, dos aulas) con `SesionClase.objects.create` sin pasar por `agregar_sesion`, llama `conflictos.revisar(horario)` y publica una `Notificacion` de tipo `horario` a los docentes.

`--limpiar` borra en orden `Notificacion`, `Conflicto`, `SesionClase`, `Horario`, `GrupoEstudiante`, `Materia`, `Aula`, `DisponibilidadDocente` y **solo** los usuarios de la lista explícita de usernames del seed; nunca un `Usuario.objects.all().delete()`, para no arrastrar cuentas ajenas a la demo.

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps.panel.CargarDemoTest --settings=config.settings`
Expected: PASS (5 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/panel apps/conflictos
git commit -m "feat(panel): comando cargar_demo con datos de prueba idempotentes"
```

---

## Task 13: Recorrido de aceptación y limpieza de defectos de navegación

**Files:**
- Modify: `apps/horarios/views.py` (`error.message` → `" ".join(error.messages)`)
- Modify: `templates/base.html` (navegación por rol)
- Modify: `apps/panel/tests.py`

**Interfaces:**
- Consumes: todo lo anterior.
- Produces: navegación coherente y una suite de aceptación.

- [ ] **Step 1: Escribir los tests en rojo**

```python
class RecorridoTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", verbosity=0)

    def test_estudiante_ve_su_horario(self):
        self.client.force_login(Usuario.objects.get(username="estudiante.demo"))
        respuesta = self.client.get(reverse("panel_estudiante"))
        self.assertContains(respuesta, "Sistemas Distribuidos")
        self.assertContains(respuesta, "Matriz de Clases")

    def test_docente_ve_su_disponibilidad_y_rejilla(self):
        self.client.force_login(Usuario.objects.get(username="e.ramos"))
        respuesta = self.client.get(reverse("panel_docente"))
        self.assertContains(respuesta, "Disponibilidad")
        self.assertContains(respuesta, "Horas asignadas")

    def test_administrador_resuelve_un_conflicto(self):
        self.client.force_login(Usuario.objects.get(username="admin"))
        conflicto = Conflicto.objects.filter(estado="pendiente").first()
        self.client.post(reverse("conflictos:resolver", args=[conflicto.pk]))
        self.assertEqual(Conflicto.objects.get(pk=conflicto.pk).estado, "resuelto")

    def test_quitar_sesion_con_error_muestra_mensaje_sin_romperse(self):
        # Defecto actual: `error.message` sobre un ValidationError con lista -> AttributeError.
        self.client.force_login(Usuario.objects.get(username="admin"))
        horario = Horario.objects.get(periodo="2026-1")
        horario.estado = Horario.Estado.PUBLICADO
        horario.save(update_fields=["estado"])
        sesion = horario.sesiones.first()
        respuesta = self.client.post(
            reverse("horarios:quitar_sesion", args=[sesion.pk]), follow=True)
        self.assertContains(respuesta, "publicado")

    def test_todas_las_rutas_principales_responden(self):
        self.client.force_login(Usuario.objects.get(username="admin"))
        for nombre in ["inicio", "panel_administrador", "panel_docente",
                       "panel_estudiante", "horarios:lista", "notificaciones:bandeja",
                       "conflictos:lista", "recursos:inicio", "recursos:materias",
                       "recursos:aulas", "recursos:grupos"]:
            with self.subTest(ruta=nombre):
                self.assertIn(self.client.get(reverse(nombre)).status_code, (200, 302))
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.panel.RecorridoTest --settings=config.settings`
Expected: FAIL — la sesión sembrada es de un horario en borrador pero `quitar_sesion` lanza `AttributeError`; y faltan textos en las plantillas.

- [ ] **Step 3: Implementar**

Corregir los dos `error.message` de `apps/horarios/views.py`. En `base.html`, navegación por rol usando `request.user.especializado().rol` con enlaces a cada panel, horarios, conflictos (solo administrador) y notificaciones. Ajustar los textos que falten en las plantillas de panel.

- [ ] **Step 4: Ejecutar la suite completa**

Run: `.venv/Scripts/python.exe -m django test apps --settings=config.settings`
Expected: PASS — toda la suite, incluidos los 25 tests originales.

- [ ] **Step 5: Recorrido manual**

```bash
.venv/Scripts/python.exe manage.py migrate
.venv/Scripts/python.exe manage.py cargar_demo
.venv/Scripts/python.exe manage.py runserver 127.0.0.1:8000
```

Entrar como `estudiante.demo`, `e.ramos` y `admin` (contraseña `kairos2026`) y comprobar los seis puntos de aceptación del spec. Anotar en el commit cualquier desviación encontrada.

- [ ] **Step 6: Commit**

```bash
git add apps templates
git commit -m "fix: navegación por rol y errores de validación que rompían la navegación"
```

---

# Oleada 2 — Carpetas de patrón

## Task 14: Patrón State para el ciclo de vida del horario

**Files:**
- Create: `apps/horarios/patrones/estado_horario.py`
- Create: `apps/horarios/migrations/0003_horario_estado_en_revision_archivado.py`
- Modify: `apps/horarios/models.py` (nuevas opciones de `Estado`)
- Modify: `apps/horarios/services.py` (`publicar_horario` usa el estado)
- Modify: `apps/horarios/tests.py`

**Interfaces:**
- Consumes: `Horario.Estado`.
- Produces: `EstadoHorario(ABC)` con `nombre`, `puede_editar()`, `puede_publicar()`, `transiciones()`; clases `Borrador`, `EnRevision`, `Publicado`, `Archivado`; `estado_de(horario) -> EstadoHorario`; `ESTADOS` (dict por nombre).

- [ ] **Step 1: Escribir los tests en rojo**

```python
class EstadoHorarioTest(TestCase):
    def test_borrador_puede_editarse_y_publicarse(self):
        estado = estado_de(Horario(estado="borrador"))
        self.assertTrue(estado.puede_editar() and estado.puede_publicar())

    def test_publicado_no_se_edita_ni_se_republica(self):
        estado = estado_de(Horario(estado="publicado"))
        self.assertFalse(estado.puede_editar())
        self.assertFalse(estado.puede_publicar())
        self.assertEqual(estado.transiciones(), ("archivado",))

    def test_publicar_horario_publicado_usa_el_estado(self):
        with self.assertRaises(ValidationError):
            publicar_horario(self.horario_publicado)

    def test_archivado_no_publica(self):
        self.assertFalse(estado_de(Horario(estado="archivado")).puede_publicar())
```

- [ ] **Step 2: Verificar que falla**

Run: `.venv/Scripts/python.exe -m django test apps.horarios.EstadoHorarioTest --settings=config.settings`
Expected: FAIL con `ImportError: cannot import name 'estado_de'`.

- [ ] **Step 3: Implementar**

Añadir `EN_REVISION = "en_revision"` y `ARCHIVADO = "archivado"` a `Horario.Estado` (migración solo de `choices`). `servicios.publicar_horario` reemplaza su comprobación directa por `estado_de(horario).puede_publicar()` y conserva el mensaje de error actual.

- [ ] **Step 4: Verificar que pasa**

Run: `.venv/Scripts/python.exe -m django test apps --settings=config.settings`
Expected: PASS — toda la suite.

- [ ] **Step 5: Commit**

```bash
git add apps/horarios
git commit -m "feat(horarios): patrón State para el ciclo de vida del horario"
```

---

## Task 15: Mover los patrones de `usuarios` a `patrones/`

**Files:**
- Create: `apps/usuarios/patrones/__init__.py`
- Move: `apps/usuarios/factories/` → `apps/usuarios/patrones/fabrica_usuarios/`
- Move: `apps/usuarios/builders/disponibilidad.py` → `apps/usuarios/patrones/builder_disponibilidad.py`
- Move: `apps/usuarios/services/autenticacion/` → `apps/usuarios/patrones/autenticacion/`
- Move: `apps/usuarios/services/adapters.py` → `apps/usuarios/patrones/adaptador_notificador.py`
- Move: `apps/usuarios/services/acceso.py` → `apps/usuarios/patrones/facade_acceso.py`
- Replace with shims: `apps/usuarios/factories/__init__.py`, `apps/usuarios/builders/__init__.py`, `apps/usuarios/builders/disponibilidad.py`, `apps/usuarios/services/autenticacion/__init__.py`, `apps/usuarios/services/adapters.py`, `apps/usuarios/services/acceso.py`

**Interfaces:**
- Consumes: imports existentes en `apps/panel/views/*`, `apps/usuarios/views.py`, `apps/usuarios/tests.py`.
- Produces: mismos nombres públicos, rutas nuevas en `apps.usuarios.patrones.*`; las rutas viejas siguen importables.

- [ ] **Step 1: Mover el contenido sin cambios de lógica**

`git mv` de cada archivo. Ajustar solo imports relativos: dentro de `patrones/fabrica_usuarios/`, `from apps.usuarios.models import ...` sigue siendo absoluto y funciona; en `patrones/builder_disponibilidad.py`, `from apps.usuarios.models import ...` (absoluto) se mantiene; en `patrones/autenticacion/*.py`, `from .base import ...` se mantiene.

- [ ] **Step 2: Escribir los shims**

Cada ruta antigua re-exporta explícitamente lo público, por ejemplo `apps/usuarios/services/acceso.py`:

```python
from apps.usuarios.patrones.facade_acceso import AccesoError, AccesoFacade  # noqa: F401
```

`apps/usuarios/patrones/__init__.py` no importa nada (evita ciclos).

- [ ] **Step 3: Verificar que nada se rompió**

Run: `.venv/Scripts/python.exe -m django test apps --settings=config.settings`
Expected: PASS — la suite completa, sin haber editado ningún test.

- [ ] **Step 4: Commit**

```bash
git add apps/usuarios
git commit -m "refactor(usuarios): patrones aislados en apps/usuarios/patrones con re-exportación"
```

---

## Task 16: Mover los patrones de `horarios` a `patrones/`

**Files:**
- Move: `apps/horarios/fabricas.py` → `apps/horarios/patrones/fabrica_modalidad.py`
- Move: `apps/horarios/builders.py` → `apps/horarios/patrones/builder_horario.py`
- Move: `apps/horarios/adaptadores.py` → `apps/horarios/patrones/adaptador_sesiones.py`
- Move: `apps/horarios/facade.py` → `apps/horarios/patrones/facade_horarios.py`
- Move: `apps/horarios/reglas.py` → `apps/horarios/patrones/reglas.py`
- Replace with shims: los cinco archivos originales

**Interfaces:**
- Consumes: `services.py` (`from .fabricas import obtener_fabrica`, `from .reglas import HorarioEditable`), `builders.py` (`from . import services`), `facade.py` (`from . import selectors, services`), `apps/recursos/services.py` y las vistas.
- Produces: mismos nombres; `apps.horarios.patrones.*` como ruta canónica.

- [ ] **Step 1: Mover y ajustar imports relativos**

En `patrones/`, las referencias al paquete suben un nivel: `from ..models import Horario`, `from .. import services`, `from ..services import DatosSesion`, `from .. import selectors`. Entre patrones, los imports son hermanos: `facade_horarios.py` hace `from .adaptador_sesiones import AdaptadorCSV`.

- [ ] **Step 2: Escribir los shims**

```python
# apps/horarios/fabricas.py
from .patrones.fabrica_modalidad import (  # noqa: F401
    FABRICAS, FabricaModalidad, FabricaPresencial, FabricaVirtual,
    DescriptorPresencial, DescriptorSesion, DescriptorVirtual, obtener_fabrica,
)
```

`facade.py` debe seguir exponiendo `HorarioFacade` y la instancia `horarios`. `reglas.py` debe seguir exponiendo `REGLAS_POR_DEFECTO` y las cinco reglas.

- [ ] **Step 3: Verificar**

Run: `.venv/Scripts/python.exe -m django test apps --settings=config.settings`
Expected: PASS — suite completa.

- [ ] **Step 4: Commit**

```bash
git add apps/horarios
git commit -m "refactor(horarios): patrones aislados en apps/horarios/patrones con re-exportación"
```

---

## Task 17: Mover los patrones de `recursos`, `conflictos` y `notificaciones`

**Files:**
- Create: `apps/recursos/patrones/__init__.py`
- Move: `apps/recursos/services.py` (funciones de fábrica de aulas) → `apps/recursos/patrones/fabrica_aulas.py`
- Move: `apps/recursos/facade.py` → `apps/recursos/patrones/facade_recursos.py`
- Create: `apps/conflictos/patrones/__init__.py`
- Move: `apps/conflictos/estrategias.py` → `apps/conflictos/patrones/estrategias.py`
- Move: `apps/conflictos/repositorios.py` → `apps/conflictos/patrones/repositorios.py`
- Move: `apps/conflictos/services.py` (`ConflictosFacade`) → `apps/conflictos/patrones/facade_conflictos.py`
- Create: `apps/notificaciones/patrones/__init__.py` (ya existe desde la Tarea 1)
- Replace with shims: `apps/recursos/facade.py`, `apps/conflictos/estrategias.py`, `apps/conflictos/repositorios.py`, `apps/conflictos/services.py`

**Interfaces:**
- Consumes: `apps.recursos.views` (`recursos.guardar`, `recursos.eliminar`), `apps.horarios.reglas` (`from apps.conflictos.services import detectar_conflictos`), `apps.conflictos.admin`, vistas de consola.
- Produces: mismos nombres públicos; `CLASES_AULA`, `clase_aula`, `crear_aula` se importan desde `apps.recursos.services` (shim) y viven en `patrones/fabrica_aulas.py`.

- [ ] **Step 1: Mover `recursos`**

`services.py` conserva el CRUD y la matrícula; solo las tres piezas de fábrica (`CLASES_AULA`, `clase_aula`, `crear_aula`) se mueven a `patrones/fabrica_aulas.py`. `services.py` re-exporta esas tres para no tocar vistas ni tests:

```python
from .patrones.fabrica_aulas import CLASES_AULA, clase_aula, crear_aula  # noqa: F401
```

`patrones/fabrica_aulas.py` importa `from ..models import AulaLaboratorio, AulaTeorica, TipoAula`.

- [ ] **Step 2: Mover `conflictos`**

`patrones/estrategias.py` y `patrones/repositorios.py` con imports `from ..models import Conflicto` y `from apps.horarios.models import ...`. `patrones/facade_conflictos.py` con `from .estrategias import ConflictoAula, ConflictoDocente, ConflictoGrupo`, `from .repositorios import RepositorioConflictos, RepositorioSesionesDjango` y `from ..models import Conflicto`.

`apps/conflictos/services.py` debe seguir exponiendo `detectar_conflictos`, `DetectorConflictos`, `Hallazgo`, `ConflictosFacade` y la instancia `conflictos`, porque `apps/horarios/reglas.py` y el admin los importan de ahí.

- [ ] **Step 3: Verificar**

Run: `.venv/Scripts/python.exe -m django test apps --settings=config.settings`
Expected: PASS — suite completa, sin editar tests.

- [ ] **Step 4: Comprobar el mapa de patrones**

Run: `find apps -path "*patrones*" -name "*.py" | sort`
Expected: aparecen `fabrica_usuarios/`, `builder_disponibilidad.py`, `autenticacion/`, `adaptador_notificador.py`, `facade_acceso.py`, `fabrica_modalidad.py`, `builder_horario.py`, `adaptador_sesiones.py`, `facade_horarios.py`, `reglas.py`, `mediador_sesion.py`, `estado_horario.py`, `fabrica_aulas.py`, `facade_recursos.py`, `estrategias.py`, `clasificacion.py`, `repositorios.py`, `facade_conflictos.py`, `observer.py`.

- [ ] **Step 5: Commit**

```bash
git add apps
git commit -m "refactor(patrones): recursos, conflictos y notificaciones en carpetas dedicadas"
```

---

## Cierre

- [ ] `.venv/Scripts/python.exe -m django test apps --settings=config.settings` en verde (suite completa).
- [ ] `.venv/Scripts/python.exe -m django makemigrations --check --dry-run` sin cambios pendientes.
- [ ] Recorrido manual de los seis puntos de aceptación del spec, con `cargar_demo` aplicado.
- [ ] Commit final sin push; el usuario revisa y publica.
