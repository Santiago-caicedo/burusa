---
name: burusa-validar-datos
description: Auditar datos maestros de Burusa antes de importar.
disable-model-invocation: true
---

# burusa-validar-datos

Lee data/README.md y reglas. Inspecciona las fuentes autorizadas; reporta archivo/fila, SKU duplicado, FK inexistente, unidad incompatible, factor/rendimiento no positivo, ciclo, costo desconocido, dato faltante, fecha de corte incoherente. Muestra totales de apertura y preview sin escribir BD. No corrijas silenciosamente ni uses ejemplos como reales. No muestres información privada innecesaria.
