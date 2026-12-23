# Estado del proyecto
- Fase actual: F0 (planificación), sin iniciar ejecución.
- Código: no creado. Pruebas: no ejecutadas. Datos reales: no recibidos.
- Próxima tarea: revisar contexto y plantillas; detectar contradicciones y datos pendientes; proponer plan F0 para aprobación.

## Actualizar al cerrar cada sesión
Fecha | fase | objetivo | archivos modificados | comandos/pruebas y resultado | pendientes/bloqueos | decisión/commit (si existe) | siguiente acción autorizada.

## Bitácora
2026-12-23 | V1 construida de una vez (D009) | 11 apps en `apps/`, plantillas, estilos con la marca, `.env`, carga inicial `setup_burusa` | `manage.py check` sin problemas; `makemigrations --check` sin cambios; migrado en PostgreSQL `burusacookies_db`; `manage.py test apps`: 33 pruebas OK; revisado en navegador (entrada, inicio, sabores, formulario de pedido) | Pendientes: D013, D014, D015; inventario inicial real en cero; sin Git todavía; sin prueba de concurrencia real ni de respaldo | Siguiente: el propietario valida precios, recetas en gramos y reglas de empaque.
