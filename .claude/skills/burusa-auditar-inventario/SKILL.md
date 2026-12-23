---
name: burusa-auditar-inventario
description: Revisar lógica de stock, recetas, transformación, reservas y estados.
disable-model-invocation: true
---

# burusa-auditar-inventario

Lee las secciones 3–7, 9 y 13 del contexto. Revisa servicios, modelos, constraints y tests. Comprueba físico = ledger, disponible = físico − reserva, unidades, atomicidad, idempotencia, cancelaciones, costo histórico, no doble descuento, SQLite vs PostgreSQL. Busca escenarios de doble clic, fallo parcial y concurrencia. Ejecuta pruebas pertinentes solo en entorno de test y con permisos; reporta severidad, archivo/línea, evidencia y solución propuesta. No modifiques producción ni datos reales.
