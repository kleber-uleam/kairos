# Módulo de horarios

Creación, edición, consulta, importación/exportación y publicación de los horarios
de cada periodo, con la rejilla semanal que usan los tres roles.

## Funcionalidades

| Quién | Qué puede hacer | Ruta |
|---|---|---|
| Usuario con sesión | Lista de horarios visibles según su rol, con filtro por periodo | `/horarios/` |
| Usuario con sesión | Detalle del horario con todas sus sesiones | `/horarios/<id>/` |
| Usuario con sesión | Rejilla semanal imprimible | `/horarios/<id>/rejilla/` |
| Usuario con sesión | Exportar el horario a CSV, JSON o TXT | `/horarios/<id>/exportar/` |
| Usuario con sesión | Consultar por aula, docente, grupo o estudiante | `/horarios/consulta/` |
| Administrador | Crear un horario (periodo, nombre, modalidad) | `/horarios/crear/` |
| Administrador | Importar un horario desde un archivo `.csv` o `.json` | `/horarios/importar/` |
| Administrador | Agregar una sesión a un horario editable | `/horarios/<id>/sesiones/agregar/` |
| Administrador | Quitar una sesión | `/horarios/sesiones/<id>/quitar/` |
| Administrador | Mover una sesión, con las aulas libres de la franja como sugerencia | `/horarios/sesiones/<id>/mover/` |
| Administrador | Publicar el horario | `/horarios/<id>/publicar/` |

## Clases (`models.py`)

- **`Horario`**: `periodo`, `nombre`, `estado` y `modalidad`.
  - `Estado`: borrador, en revisión, publicado y archivado.
  - `Modalidad`: presencial o virtual.
- **`SesionClase`**: una franja del horario. Guarda `materia`, `grupo` y `aula` como
  texto (así un horario importado no depende del catálogo), el `profesor` como
  referencia a la cuenta y `dia` (1 a 6) con `hora_inicio` y `hora_fin`.

## Patrones de diseño

| Patrón | Dónde | Para qué |
|---|---|---|
| **Builder** | `patrones/builder_horario.py` | Arma el horario con todas sus sesiones y, si se pide, lo publica, en una sola transacción |
| **State** | `patrones/estado_horario.py` | Borrador, en revisión, publicado y archivado deciden si se puede editar o publicar y a qué estado se puede pasar |
| **Abstract Factory** | `patrones/fabrica_modalidad.py` | Cada modalidad aporta su familia: las reglas de validación y el descriptor de sesiones |
| **Strategy** (reglas) | `patrones/reglas.py` | `HorarioEditable`, `HorasCoherentes` y `SinConflictos`, más el aula o el enlace obligatorio de cada modalidad, se aplican como lista |
| **Strategy** (exportación) | `patrones/exportacion.py` | CSV, JSON y TXT son estrategias intercambiables que comparten las mismas claves |
| **Template Method** | `patrones/importacion.py` | El esqueleto leer → convertir → validar → crear es común; CSV y JSON solo cambian la conversión |
| **Adapter** | `patrones/adaptador_sesiones.py` | Convierte las filas del archivo (docente por `username`, día por nombre) en `DatosSesion` |
| **Mediator** | `patrones/mediador_sesion.py` | Al mover una sesión coordina disponibilidad del docente, tipo y capacidad del aula y cruces, sin que esas piezas se conozcan |
| **Facade** | `patrones/facade_horarios.py` | `HorarioFacade`: punto único para crear, importar, consultar y exportar |
| **Prototype** | `services.py` (`clonar_horario`) | Copia un horario y sus sesiones como borrador de otro periodo |

## Principios SOLID

- **S**: las vistas solo coordinan. Escribir es de `services.py`, leer es de
  `selectors.py` y armar la rejilla es de `presentacion.py`.
- **O**: una modalidad nueva es una fábrica nueva y un formato de exportación nuevo
  es una estrategia nueva, sin tocar las existentes.
- **L**: las fábricas concretas y las estrategias se usan por su contrato abstracto.
- **I**: `ReglaAsignacion`, `EstrategiaExportacion`, `AdaptadorSesiones`,
  `ImportadorHorario` y `DescriptorSesion` son contratos con un solo propósito.
- **D**: el mediador y el facade reciben el detector de conflictos y el catálogo
  por inyección, así se pueden sustituir en las pruebas.

## Reglas importantes

- Un horario **publicado no se edita**: no admite agregar, quitar ni mover sesiones.
  Un borrador solo lo ven la administración y el docente titular; el publicado lo
  consulta cualquier usuario con sesión.
- Toda sesión pasa por las reglas de su modalidad: **hora de inicio menor que la de
  fin**, **sin choques** de docente, grupo o aula en el mismo periodo, y **aula**
  (presencial) o **enlace que empiece con `http`** (virtual).
- El docente debe estar dentro de su **disponibilidad declarada**. Si no declaró
  ninguna franja, se permite programar: sin datos no significa "no disponible".
- **Solo se exportan horarios publicados.** Los tres formatos comparten las claves
  `asignatura, docente, paralelo, espacio, dia, desde, hasta`, así que un archivo
  exportado se puede volver a importar sin retocarlo.
- **No se publica un horario sin sesiones.**
- Al publicar o mover una sesión se avisa a los docentes afectados a través del bus
  de eventos de `apps.notificaciones`.

## Pruebas

```
python manage.py test apps.horarios
```
