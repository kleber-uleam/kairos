# Kairós — Completitud de módulos, paneles por rol y patrones (Diseño)

**Fecha:** 2026-12-04
**Rama:** `feature/panel`
**Estado:** aprobado para planificación (enfoque B, dos oleadas)

---

## 1. Intención y por qué

El proyecto Kairós ya tiene la lógica de dominio más difícil resuelta: un modelo de
usuarios con roles y polimorfismo, un módulo de recursos académicos completo con
matrícula y reportes, un módulo de horarios con validación por modalidad, y un
módulo de conflictos con detección por estrategias, repositorio y resolución.

Lo que falta no es lógica de dominio: es **la capa que hace ese dominio usable por
las tres personas que lo van a presentar**. Hoy el sistema se puede recorrer por el
admin de Django y por las plantillas crudas de horarios y recursos, pero:

- no hay forma de iniciar sesión, de modo que los roles y permisos existen en el
  modelo y no se ejercen en ningún lado;
- no existe el panel de administrador, docente ni estudiante que las imágenes de
  `docs/` describen, de modo que no hay dónde ver un horario correcto ni resolver
  un conflicto;
- el módulo de conflictos tiene servicios probados pero **ninguna vista**, así que
  el administrador solo puede resolver desde el admin de Django;
- no hay notificaciones, aunque el dominio produce los tres eventos que valen la
  pena notificar (horario publicado, conflicto detectado, disponibilidad declarada);
- no hay datos de prueba, así que una presentación empieza con una base vacía;
- tres de los ocho patrones de diseño que la tabla del curso exige (Mediator,
  Observer, State) no existen, y los cinco que sí existen están mezclados con
  servicios y modelos en vez de aislados en carpetas dedicadas.

El objetivo de este trabajo es cerrar esos huecos **sin reescribir lo que ya
funciona** y sin romper los 25 tests que hoy pasan.

## 2. Definición de hecho (fijada por el usuario)

1. Un recorrido del sistema refleja un horario correcto **como estudiante** y
   **como docente**.
2. El **administrador resuelve conflictos de horario** con facilidad desde la
   aplicación.
3. Es posible **ver las notificaciones** de cada tipo de usuario.
4. La interfaz es manejable y **no hay defectos al navegar**.
5. Los **tests de cada módulo pasan**, escribiéndolos primero en rojo y luego
   implementando la solución.

## 3. Estado de partida verificado

Comprobado ejecutando el proyecto, no leyéndolo:

- `python -m django test apps` → **25 tests, OK**.
- Django 5.2.19, Python 3.14.7, SQLite, sin dependencias externas.
- Árbol de trabajo limpio en `feature/panel`.

### 3.1 Módulo por módulo

| Módulo | Sólido hoy | Hueco frente a la tabla |
|---|---|---|
| **usuarios** (Lozada) | `Usuario/Estudiante/Docente/Administrador` con `ROL_FIJO`, `permisos_del_rol`, `DisponibilidadDocente`; Abstract Factory, Builder + Director, Strategy de autenticación, Adapter de notificación, `AccesoFacade` | Sin vistas ni URLs: **no hay registro, login ni logout**. `permisos_del_rol` no lo consume nadie. Sin UI de disponibilidad. La disponibilidad no se consulta al programar. |
| **recursos** (Juan) | CRUD completo de materias, aulas y grupos; matrícula con reglas; reportes; Facade, selectors, formularios, plantillas y tests | Nada bloqueante. `Aula.admite()` y `puede_recibir()` existen y **nadie los llama** al crear una sesión. |
| **horarios** (Leones) | Horario/SesionClase, Abstract Factory por modalidad, Builder, Adapter CSV, reglas, `validar_asignacion`, Facade, Prototype | `selectors.por_estudiante` **roto** (`estudiante.grupo` no existe). Sin listado, rejilla ni consulta por estudiante/profesor/grupo/aula en UI. `quitar_sesion_view` y `publicar_horario_view` leen `error.message` sobre `ValidationError` con lista → `AttributeError`. |
| **conflictos** | Modelo con constraints, Strategy por tipo, Repository, detector inyectable, Facade `revisar/consultar/sugerir/resolver` | **Sin vistas, URLs ni plantillas.** Sin clasificación de prioridad. Solo resoluble desde el admin de Django. |
| **panel** | Portada de marketing | No existe el panel de ningún rol ni las notificaciones. |

### 3.2 Transversal

- Patrones presentes: Abstract Factory, Builder, Facade, Adapter, Strategy (más
  Prototype y Repository, que no estaban en la lista pero se conservan).
- Patrones ausentes: **Mediator, Observer, State**.
- No existe `templates/components/`.
- No existe comando de datos de prueba.
- `SesionClase` guarda `materia`, `grupo` y `aula` como texto libre; los reportes
  cruzan por comparación de cadenas.

## 4. Alcance

### 4.1 La tabla, completa

La tabla del curso se corta en la imagen tras la fila de Conflictos. Se asume:

| Integrante | Módulo | Clases | Responsabilidades |
|---|---|---|---|
| Lozada | Usuario y acceso | Usuario, Estudiante, Docente, Administrador | Registro, login, roles y permisos, disponibilidad |
| Juan | Recursos académicos | Materia, GrupoEstudiante, Aula, TipoAula, AulaTeórica, AulaLaboratorio | CRUD, matrícula, reportes |
| Leones | Programación de horarios | Horario, SesionClase | Crear por periodo, agregar/quitar sesiones, `validarAsignacion`, publicar, consultas |
| — | Conflictos | Conflicto + detección entre SesionClase | Detectar, clasificar, resolver, consultar |
| **asumido** | **Notificaciones** | Notificación + observadores | Avisar por rol de horario publicado, conflicto y disponibilidad |
| **asumido** | **Paneles** | Paneles por rol | Consola de administrador, docente y estudiante |

Si el quinto/sexto módulo real es otro (p. ej. Reportes), entra como una tarea más
del plan sin alterar la arquitectura.

### 4.2 Objetivos

1. Autenticación real por rol con registro, login y logout, y guardas de acceso.
2. Tres paneles que reproducen las imágenes de `docs/`: administrador, docente y
   estudiante, con datos reales de la base.
3. Módulo de notificaciones propio, con Observer y bandeja por usuario.
4. Consola de conflictos en la aplicación: detectar, clasificar por prioridad,
   sugerir y resolver.
5. Vistas de horario: listado, rejilla semanal y consulta por estudiante, docente,
   grupo y aula.
6. Comando de datos de prueba sólidos (`cargar_demo`).
7. Los ocho patrones de la tabla, cada uno en su carpeta dedicada.
8. Tests por módulo, escritos en rojo primero.

### 4.3 No objetivos

- No se migran `SesionClase.materia/grupo/aula` a claves foráneas (ver §8.1).
- No se añaden dependencias de terceros: se mantiene Django puro.
- No se despliega ni se hace push; los commits los revisa el usuario.
- No se implementa correo real: el Adapter de notificación por consola sigue siendo
  el de desarrollo.
- No se toca la portada de marketing (`templates/panel/inicio.html`) salvo la
  navegación.

### 4.4 Anti-objetivos

- Duplicar la lógica de conflictos en las vistas: la UI llama a las Facades.
- Duplicar estilos: todo panel usa los tokens de `static/css/base.css`.
- "Arreglar" tests debilitando aserciones para que pasen.
- Reescribir el dominio ya probado para que encaje en una carpeta nueva.

## 5. Restricciones

- **Compatibilidad hacia atrás de imports:** tras mover un patrón de carpeta, la
  ruta vieja debe seguir funcionando (módulo de re-exportación) hasta que todo el
  código migre. Los 25 tests existentes no se editan para acomodar la mudanza.
- **Nombres de URL globales para paneles:** `apps/usuarios/factories/*.py` ya
  devuelven `url_name="panel_administrador"`, `"panel_docente"` y
  `"panel_estudiante"`. Esos tres nombres, sin espacio de nombres, son el contrato.
- **Django 5.2 / Python 3.14, SQLite:** sin `django-filter`, sin DRF.
- **Español** en modelos, vistas, plantillas y mensajes, como el resto del proyecto.
- **TDD:** cada tarea escribe su test en rojo antes de implementar.

## 6. Enfoques considerados

**A · Reorganización total de una vez.** Mover todos los patrones a
`apps/<app>/patrones/` y añadir en el mismo cambio Mediator, Observer, State y toda
la UI. Deja la estructura final limpia, pero es un cambio que toca cada import y
cada test junto con funcionalidad nueva: cuando algo falla no se sabe si fue la
mudanza o la funcionalidad. **Descartado.**

**B · Dos oleadas (elegido).** Oleada 1 completa el producto: auth y roles, tres
paneles, notificaciones con Observer, consola de conflictos, vistas de horario,
validador de disponibilidad/capacidad con Mediator, y datos de prueba. Oleada 2
mueve los patrones existentes a carpetas dedicadas con re-exportación y añade State.
Cada oleada se revisa y se commitea por separado; los tests quedan verdes al final
de cada tarea, no solo al final de la oleada.

**C · Solo patrones y carpetas.** Cumple lo estructural con vistas mínimas, pero no
llega al recorrido de aceptación. **Descartado.**

## 7. Arquitectura

### 7.1 Oleada 1 — producto

```
apps/
  usuarios/
    forms.py                 RegistroForm, LoginForm, DisponibilidadForm
    decoradores.py           rol_requerido, usuario_actual
    views.py                 login, logout, registro, panel de disponibilidad
    services/panel.py        panel_de(usuario) -> str   (usa las factorías)
  horarios/
    patrones/
      mediador_sesion.py     MediadorSesion (nuevo)
    selectors.py             + rejilla, + por_estudiante corregido
    views.py                 + listado, rejilla, consulta, mover sesión
  conflictos/
    patrones/
      clasificacion.py       ClasificadorPrioridad (Strategy, nuevo)
    views.py                 + lista, resolver, sugerencias
  notificaciones/            (app nueva)
    models.py                Notificacion
    patrones/observer.py     Evento, Observador, Sujeto, ObservadorNotificacion
    eventos.py               bus + publicar()
    selectors.py             bandeja(usuario), no_leidas(usuario)
    views.py                 bandeja, marcar leída
  panel/
    views/                   __init__, inicio, administrador, docente, estudiante, notificaciones
    management/commands/cargar_demo.py
templates/
  components/                _shell, _sidebar, _topbar, _metrica, _campana,
                             _rejilla_semanal, _bloque_sesion, _tarjeta_conflicto,
                             _vacio, _pestanas
  panel/                     administrador, docente, estudiante, notificaciones
  usuarios/                  login, registro, disponibilidad
static/css/panel.css
```

**Flujo de una sesión publicada:** `horarios.services.publicar_horario` →
`notificaciones.eventos.publicar(Evento(...))` → `Sujeto.notificar` →
`ObservadorNotificacion` escribe una `Notificacion` por estudiante y docente
afectado. Las vistas de panel nunca escriben notificaciones directamente.

**Flujo de resolución de un conflicto:** la consola llama
`MediadorSesion.mover(...)`, que valida disponibilidad del docente, capacidad y
tipo de aula, y cruces, y solo entonces mueve la sesión; después
`ConflictosFacade.resolver` confirma y publica la notificación.

### 7.2 Oleada 2 — carpetas de patrón

Cada patrón pasa a `apps/<app>/patrones/`. El archivo viejo se convierte en un
módulo de re-exportación explícito de sus nombres públicos, de modo que todos los
imports actuales —incluidos los de los tests— siguen funcionando.

Mapa final:

| Patrón | Carpeta dedicada | Origen |
|---|---|---|
| Abstract Factory | `usuarios/patrones/fabrica_usuarios/`, `horarios/patrones/fabrica_modalidad.py`, `recursos/patrones/fabrica_aulas.py` | existente |
| Builder | `horarios/patrones/builder_horario.py`, `usuarios/patrones/builder_disponibilidad.py` | existente |
| Facade | `*/patrones/facade_*.py` | existente |
| Adapter | `horarios/patrones/adaptador_sesiones.py`, `usuarios/patrones/adaptador_notificador.py` | existente |
| Strategy | `conflictos/patrones/estrategias.py`, `conflictos/patrones/clasificacion.py`, `usuarios/patrones/autenticacion/` | existente + nuevo |
| Mediator | `horarios/patrones/mediador_sesion.py` | **nuevo** (oleada 1) |
| Observer | `notificaciones/patrones/observer.py` | **nuevo** (oleada 1) |
| State | `horarios/patrones/estado_horario.py` | **nuevo** (oleada 2) |

Observer y Mediator se crean ya en su carpeta porque son funcionalidad nueva
(notificaciones y resolución). State se deja para la oleada 2 porque es un refactor
del campo `Horario.estado` que hoy funciona y no hace falta para el recorrido.

## 8. Decisiones tomadas por mí

### 8.1 No migrar los campos de texto de `SesionClase`

Migrar `materia`, `grupo` y `aula` a claves foráneas rompería la API pública de
`DatosSesion(materia, profesor, grupo, aula, dia, inicio, fin)` que usan los 25
tests, los adaptadores CSV y la documentación de la tabla. En vez de migrar, los
servicios rellenarán referencias opcionales (`materia_ref`, `grupo_ref`,
`aula_ref`, nullable) que las consultas nuevas usan cuando existen y que caen al
texto cuando no. Cero riesgo para lo probado, consultas fiables para lo nuevo.

### 8.2 Prioridad de conflicto calculada, no almacenada

La prioridad (alta/media/baja) se deriva de tipo y de exceso de capacidad en el
momento de listar. Almacenarla obligaría a recalcularla en cada cambio de aula; un
Strategy que la calcula no puede quedar desactualizada.

### 8.3 Bandeja de notificaciones con página propia

Además de la campana con contador en la cabecera, existe
`/panel/notificaciones/` con la lista completa y el filtro por tipo. La campana
enlaza ahí: un desplegable con scroll es peor de navegar y de probar.

### 8.4 `cargar_demo` idempotente

`get_or_create` por clave natural y `--limpiar` para empezar de cero. Se puede
ejecutar dos veces sin duplicar y en una presentación no hay que recordar el
historial de la base.

### 8.5 Sin `docs/` nuevas fuera de este spec y su plan

Los paneles se ajustan a las imágenes ya existentes en `docs/`.

## 9. Lo que queda al implementador

- El contenido exacto de las plantillas y del CSS de panel, respetando los tokens
  y las clases ya definidas en `base.css`/`componentes.css`.
- Qué datos concretos puebla `cargar_demo` (nombres, materias, aulas), siempre que
  produzca al menos un conflicto pendiente resoluble.
- El orden de los `include` de componentes y los textos de las tarjetas.

## 10. Riesgos

| Riesgo | Mitigación |
|---|---|
| Mover patrones rompe imports | Re-exportación explícita + suite completa tras cada movimiento |
| Los paneles dependen de datos que aún no existen | `cargar_demo` se implementa antes de la aceptación final |
| `por_estudiante` roto oculta más fallos de consulta | Se arregla en su propia tarea con test en rojo |
| Conflictos reales generados por el seed impiden publicar | El seed crea el horario como borrador, detecta, y deja conflictos pendientes a propósito |
| Paneles enormes en un solo archivo | Un módulo de vista por rol y componentes en `templates/components/` |

## 11. Verificación y aceptación

Al final de la oleada 1, con `cargar_demo` aplicado:

1. Entrar como estudiante → panel con su horario semanal, materias y créditos, sin
   cruces.
2. Entrar como docente → panel con carga, disponibilidad declarada y su rejilla.
3. Entrar como administrador → panel con métricas reales y la lista de conflictos;
   resolver uno con el botón de la consola y ver que desaparece de pendientes.
4. Ver la campana con contador en los tres roles y abrir la bandeja.
5. Navegar todas las rutas nuevas sin `500` y sin enlaces muertos.
6. `python -m django test apps` en verde.

Al final de la oleada 2: la misma suite en verde y `apps/*/patrones/` conteniendo
los ocho patrones.
