# Módulo de conflictos

## Flujo

`services.detectar_conflictos(horario, datos)` conserva el contrato con horarios:
retorna mensajes de los hallazgos. `DetectorConflictos` obtiene sesiones que se
cruzan del repositorio y ejecuta las estrategias de docente, grupo y aula.
La búsqueda considera el mismo periodo, día y horario actual u otro publicado;
las sesiones consecutivas no se cruzan. Los intervalos inválidos se excluyen.

`ConflictosFacade.revisar` registra pares ordenados, sin duplicados por tipo.
`resolver` confirma una solución solo si ya no persiste ese tipo de conflicto.
El módulo no modifica las sesiones: esa tarea corresponde a horarios.
`consultar` devuelve registros filtrados; las vistas requieren rol administrador.
El centro permite filtrar por periodo, estado y tipo y exportar CSV.

## Diseño

- SRP: estrategias separadas de consultas y persistencia.
- OCP: el detector acepta nuevas estrategias sin cambiar el bucle principal;
  para persistir un tipo nuevo también habría que ampliar el modelo y la UI.
- LSP: las estrategias cumplen el contrato `tipo` y `detectar`.
- ISP: `RepositorioSesiones` solo expone `cruces`; `AlmacenConflictos` reúne
  las operaciones de almacenamiento utilizadas por la fachada.
- DIP: el detector y la fachada reciben colaboradores; los constructores aún
  mantienen implementaciones por defecto por compatibilidad con horarios.
- Strategy: `patrones/estrategias.py` y el bucle en `facade_conflictos.py`.
- Facade: `ConflictosFacade` centraliza revisión, consulta y resolución.
- State: `patrones/estados.py` delega transiciones de pendiente y resuelto;
  conserva los valores existentes de base de datos.

## Verificación

Desde la raíz, con dependencias instaladas y migraciones aplicadas:

```bash
python manage.py test apps.conflictos
python manage.py revisar_conflictos --periodo 2026-2
```

El segundo comando registra cruces reales en la base de datos local. Para una
verificación sin alterar datos de trabajo utiliza las pruebas automatizadas.
