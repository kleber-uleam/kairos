# Módulo de recursos académicos

Materias, aulas y grupos de estudiantes, junto con la matrícula y los reportes que
se usan para armar los horarios.

## Funcionalidades

| Área | Qué se puede hacer | Ruta |
|---|---|---|
| Materias | CRUD, búsqueda, paginación, docentes capacitados y prerrequisitos | `/recursos/materias/` |
| Materias | Detalle: docentes, prerrequisitos y grupos inscritos | `/recursos/materias/<id>/` |
| Aulas | CRUD de aulas teóricas y laboratorios, activar/desactivar, paginación | `/recursos/aulas/` |
| Aulas | Detalle con la rejilla de ocupación semanal | `/recursos/aulas/<id>/` |
| Aulas | Buscar aulas libres por día, horario, tipo y capacidad mínima | `/recursos/aulas/libres/` |
| Grupos | CRUD de grupos (paralelos) y copia de grupos a otro periodo | `/recursos/grupos/` |
| Matrícula | Integrar (uno o varios), retirar, inscribir el grupo en materias, historial | `/recursos/grupos/<id>/` |
| Matrícula | El estudiante consulta su grupo y sus materias | `/recursos/mi-matricula/` |
| Reportes | Aulas, materias, grupos y matrícula, con exportación a CSV | `/recursos/reportes/<tipo>/` |

## Clases (`models.py`)

- **`Materia`**: código, semestre, horas semanales, modalidad y tipo de aula que
  necesita. Se relaciona con los **docentes capacitados** y con sus
  **prerrequisitos** (relación de la materia consigo misma).
- **`TipoAula`**: enumeración (teórica o laboratorio).
- **`Aula`**: clase base de los espacios físicos.
  - **`AulaTeorica`**: agrega `tiene_proyector`.
  - **`AulaLaboratorio`**: agrega `numero_equipos` y `especialidad`.
- **`GrupoEstudiante`**: un paralelo de un semestre en un periodo. Tiene los
  métodos de matrícula `integrar`, `retirar` e `inscribir`.
- **`MovimientoMatricula`**: historial de quién integró o retiró a cada estudiante.

## Conceptos de POO aplicados

| Concepto | Dónde |
|---|---|
| **Herencia** | `AulaTeorica` y `AulaLaboratorio` heredan de `Aula`. Cada una fija su tipo con `TIPO_FIJO` |
| **Polimorfismo** | `capacidad_efectiva()` y `describir()`: en un laboratorio la capacidad real es el número de equipos. La búsqueda de aulas libres y los reportes llaman al método sin saber qué tipo de aula es |
| **Encapsulamiento** | Las reglas de matrícula viven dentro de `GrupoEstudiante` (cupo, semestre, un grupo por periodo). Desde afuera solo se llama a `integrar()` |
| **Abstracción e interfaces** | `GestionaMatricula` y `EspacioFisico` (`interfaces.py`, con `Protocol`) |
| **Relaciones entre objetos** | Materia ↔ Docente (muchos a muchos), Materia → Materia (prerrequisitos), Grupo ↔ Estudiante, Grupo ↔ Materia |

## Patrones de diseño

| Patrón | Archivo | Para qué |
|---|---|---|
| **Factory** | `patrones/fabrica_aulas.py` | Crea `AulaTeorica` o `AulaLaboratorio` según el tipo pedido |
| **Facade** | `patrones/facade_recursos.py` | `RecursosFacade`: punto único para el CRUD, la matrícula y los reportes. Las vistas solo hablan con ella |
| **Strategy** (tabla de funciones) | `exportar.py` | Cada reporte define sus columnas; exportar un reporte nuevo no obliga a cambiar la vista |

## Principios SOLID

- **S**: `services.py` escribe, `selectors.py` lee, `exportar.py` arma CSV y las
  vistas solo coordinan.
- **O**: para agregar un tipo de aula basta con una subclase y registrarla en la
  fábrica; para un reporte nuevo, una función en `selectors.py` y sus columnas en `exportar.py`.
- **L**: cualquier `Aula` especializada sirve donde se espera un `Aula`.
- **I**: `GestionaMatricula` solo la implementa `GrupoEstudiante`.
- **D**: las vistas dependen de `RecursosFacade`, no de los servicios concretos.

## Reglas importantes

- Los códigos se guardan normalizados (`"poo 301"` → `POO-301`) y no se pueden repetir.
- Una materia virtual no puede pedir laboratorio. Un prerrequisito debe ser de un
  semestre anterior y no puede formar ciclos.
- Un laboratorio necesita al menos 1 equipo. Un aula usada en horarios no se
  elimina: se desactiva.
- Para integrar a un estudiante: debe ser del mismo semestre, no estar en otro grupo
  del periodo y tiene que haber cupo. El cupo no puede bajar de los inscritos.
- Integrar varios e inscribir en varias materias es **todo o nada**: si uno
  falla, no se guarda ninguno.
- Los reportes cuentan solo horarios **publicados**. La búsqueda de aulas libres
  con periodo revisa también los borradores, porque se usa al planificar.

## Pruebas

```
python manage.py test apps.recursos
```
