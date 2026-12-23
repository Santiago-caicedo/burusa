# Cómo entregar datos a Claude
Plantillas CSV UTF-8, delimitador coma, cabeceras estables. Puedes crear un único Excel con una pestaña por CSV (nombre equivalente) y entregar ese libro en lugar de CSV. No combinar celdas, no usar colores como datos, una fila por registro, decimales con punto en CSV, cantidades sin símbolos, fechas ISO AAAA-MM-DD. Si utilizas Excel con coma decimal, exporta con cuidado o pide conversión validada. Campos desconocidos vacíos; cero solo si es real. No rellenar ejemplos ficticios como si fueran datos. Mantén `data/private/` fuera de Git y coloca allí el libro real o CSV llenos. Las plantillas están vacías a propósito. No duplicar fuentes de verdad.

| Archivo/pestaña | Qué representa | Reglas |
|---|---|---|
| inventario | Catálogo de artículos (incluye intermedios, empaques y terminados) | sku único; tipo sugerido MATERIA_PRIMA, PREPARACION, COMPLEMENTO, EMPAQUE_BRUTO, EMPAQUE_PREPARADO, TERMINADO; unidad_base g/ml/und; minimo opcional; activo SI/NO |
| presentaciones | Tamaños de compra | factor_base por unidad comercial, ej. tarro 250 g; proveedor opcional |
| stock_inicial | Existencias a fecha de corte | cantidad en unidad base, costo por unidad base COP si conocido, una fila por SKU o consolidar duplicados justificados |
| sabores | Catálogo de venta | sku_sabor único, sku_terminado vinculado si aplica; precio COP |
| recetas_galletas | Cabecera por sabor y versión | rendimiento en unidades de galleta; por unidad rendimiento 1 |
| receta_detalle | Una línea por componente | id_receta y sku existentes; rol INGREDIENTE/COMPLEMENTO/EMPAQUE_INDIVIDUAL; cantidad por rendimiento de cabecera |
| transformaciones | Cabecera para masa, ganache, bolsa lista, etc. | id_transformacion único por versión; SKU de salida, rendimiento esperado en unidad base |
| transformacion_detalle | Insumos de cada transformación | cantidad por lote de cabecera; no confundir con producción real |
| empaques | Cajas y reglas de consumo | caja/capacidad, por galleta/caja/pedido, modalidad, cantidad, condiciones; complementar reglas en Markdown |
| proveedores | Datos de referencia básicos | id_proveedor único; contacto opcional, no datos sensibles innecesarios |
| costos_operativos | Costos indirectos/mano obra previstos | monto, base (POR_GALLETA/POR_PEDIDO/POR_LOTE/POR_MES u otra aprobada), criterio de asignación; evitar doble conteo |

Los IDs de receta y transformación deben identificar una versión inequívoca, p.ej. R-OREO-V1. Si se repite SKU en una receta, justificar roles o consolidar. No registrar stock futuro como stock inicial. Compra histórica anterior al corte no se vuelve a ingresar para aumentar inventario. Precios de catálogo y costos son diferentes. Para las reglas de empaque y las políticas no tabulares, usa `docs/REGLAS_POR_CONFIRMAR.md`. Adjunta brand book/logos como archivo privado si quieres que Claude los use. No incluyas clientes reales ni credenciales para planificar.

## Ejemplos ficticios para entender relaciones (no importar)
- inventario: MASA-BASE, Masa base, PREPARACION, g; BOLSA-VACIA, Bolsa individual sin etiqueta, EMPAQUE_BRUTO, und; STICKER-P, Sticker pequeño, EMPAQUE_BRUTO, und; BOLSA-LISTA, Bolsa con sticker, EMPAQUE_PREPARADO, und.
- transformaciones: T-BOLSA-V1 → BOLSA-LISTA, rendimiento 1 und; detalle: BOLSA-VACIA 1 und + STICKER-P 1 und. Preparar 50 multiplica por 50.
- sabores: SAB-OREO, Oreo & Marshmallow; receta R-OREO-V1, rendimiento 1 und; detalle MASA-BASE 100 g, ganache blanco 20 g (ejemplo), Oreo 1 und, marshmallow 1 und, BOLSA-LISTA 1 und con rol EMPAQUE_INDIVIDUAL.
- empaques: caja x3 capacidad 3, consumo 1 por caja; sticker grande 1 por caja (propuesta), bolsa exterior 1 por pedido (propuesta); validar contra operación real.

Validación previa a importar: reporte de errores por archivo/fila, FK, tipos, cantidades, factores, ciclos, duplicados, unidades y costos faltantes; confirma previsualización con el propietario. Nunca importar ejemplos ni reimportar apertura sin control de idempotencia.
