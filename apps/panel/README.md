# Módulo de paneles

Portada y las tres consolas de inicio: lo primero que ve cada rol al entrar, con
sus métricas del periodo, su matriz de clases y sus pendientes.

## Funcionalidades

| Quién | Qué puede hacer | Ruta |
|---|---|---|
| Cualquiera | Portada del sistema | `/` |
| Administrador | Consola con métricas del periodo, matriz de clases y conflictos abiertos | `/panel/administrador/` |
| Docente | Panel con horas asignadas, materias, grupos, conflictos, su matriz y su disponibilidad | `/panel/docente/` |
| Estudiante | Panel con créditos/horas, paralelo, materias, cruces y su matriz | `/panel/estudiante/` |

## Clases (`models.py`)

- El panel **no define modelos**: es la capa de presentación del sistema. Trabaja
  sobre `horarios`, `recursos`, `conflictos` y `usuarios`.
- Los cálculos viven en `presentacion.py` (`resumen_administrador`,
  `resumen_docente`, `resumen_estudiante`, `conflictos_abiertos`) y la proyección
  de la rejilla se reutiliza de `apps.horarios.presentacion`.

## Patrones de diseño

| Patrón | Dónde | Para qué |
|---|---|---|
| **Facade** (reutilizado) | `apps/horarios/facade.py` | El panel docente pide sus sesiones con `horarios.consultar("profesor", pk)` |
| **Strategy** (clasificación reutilizada) | `apps/conflictos/patrones/clasificacion.py` | `PrioridadPorTipo` ordena y prioriza los conflictos abiertos de la consola |
| **Helper de contexto** | `views/comun.py` | `contexto_panel` arma de una vez el periodo vigente y los avisos sin leer |
| **Contrato de rutas** | `urls.py` | Los nombres `panel_administrador`, `panel_docente` y `panel_estudiante` son los que devuelven las fábricas de usuarios |

## Principios SOLID

- **S**: cada vista arma su contexto y delega los números en `presentacion.py`; las
  plantillas no calculan nada.
- **O**: un panel nuevo es un módulo de vistas más una entrada en `urls.py`; las
  rutas de los tres paneles actuales son el contrato que ya usan las fábricas.
- **L**: las tres vistas comparten el mismo `contexto_panel` y la misma matriz.
- **I**: `rol_requerido` limita cada panel a su rol, y quien no corresponde vuelve
  al inicio con aviso.
- **D**: los paneles dependen de los selectors y del facade, no de consultas sueltas.

## Reglas importantes

- **Cada panel exige su rol**: `/panel/administrador/` no se abre para un docente ni
  para un estudiante, y lo mismo con los otros dos.
- El administrador trabaja sobre el **periodo elegido** en la barra; si no elige
  ninguno, se usa el periodo activo.
- La consola muestra los conflictos **pendientes del periodo, ordenados por
  prioridad y como máximo seis**.
- Los **créditos** del estudiante son la suma de las horas semanales de las materias
  de su grupo, con tope de 24; su panel usa el primer grupo del periodo.
- Las cuentas de demostración se cargan con `python manage.py cargar_demo`
  (`--limpiar` deja la base como recién sembrada). La contraseña de la demo es
  `kairos2026`.

## Pruebas

```
python manage.py test apps.panel
```
