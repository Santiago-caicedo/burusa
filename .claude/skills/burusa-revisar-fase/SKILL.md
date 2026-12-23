---
name: burusa-revisar-fase
description: Verificar una fase contra criterios de aceptación y regresiones.
disable-model-invocation: true
---

# burusa-revisar-fase

Lee contexto, estado y plan aprobado. Revisa diff, migraciones, seguridad y cobertura de casos positivos/negativos. Ejecuta check, test, migraciones dry-run y lint configurado; Playwright si aplica, usando datos sintéticos y servidor local de pruebas. Si comando no existe o falla, registra el hecho. Lista criterios aprobados, fallidos y no verificados, cambios pendientes y pasos de prueba manual. No declares completa ni avances sin aprobación.
