# Registro de decisiones
No convertir propuestas en aprobaciones. Registrar ID, fecha, estado (propuesta/aprobada/rechazada/sustituida), decisión, motivo, impactos y responsable.

| ID | Estado | Decisión |
|---|---|---|
| D001 | Confirmada por alcance solicitado | V1 local integrada, 6.4 diferido; despliegue después de pruebas. |
| D002 | Propuesta de implementación | Django 5.2 LTS + SQLite local + PostgreSQL futuro, monolito modular. |
| D002b | Aprobada por el propietario 2026-12-23 | PostgreSQL desde el inicio, base `burusacookies_db`; sustituye el SQLite local de D002. |
| D003 | Propuesta | Reservas antes de consumo; producción y empaque por eventos reales. |
| D004 | Pendiente | Recetas/stock/precios reales, presentación/unidades, factores. |
| D005 | Pendiente | Política de cajas, empaque anticipado, pedidos y cancelación/contraentrega. |
| D006 | Propuesta | Costo promedio ponderado móvil, snapshots históricos y ventas finalizadas como reconocimiento administrativo. |
| D007 | Pendiente | Estrategia exacta de producto terminado vs fabricación a pedido, asignación de reservas. |
| D008 | Pendiente | Marca, UX y roles reales, precisión de cantidades y costos. |
| D009 | Aprobada por el propietario 2026-12-23 | Construir V1 completa sin esperar aprobación fase por fase. Arquitectura: una app Django por módulo. |
| D010 | Aprobada por el propietario 2026-12-23 | Identidad visual tomada de `Documents/burusa/Web`: azul #0C2798, mantequilla #FFC83D, Fraunces + Figtree, logo, corona y fotos de galletas. Resuelve la parte de marca de D008. |
| D011 | Implementada como propuesta, por confirmar | Pedido: RECIBIDO → CONFIRMADO (reserva) → EN_PREPARACION (horneado consume ingredientes) → DESPACHADO (salen galletas y empaque) → FINALIZADO. Primero se usan galletas listas; solo lo faltante reserva ingredientes. Cancelar libera reservas; lo horneado queda como galleta disponible. |
| D012 | Implementada como propuesta, por confirmar | Pago anticipado exige pago completo para confirmar; contraentrega no. La venta se reconoce al finalizar. |
| D013 | CONFLICTO por resolver | Precios: la web publica $7.000 y $8.000; el prototipo tenía $8.000 a $10.000. Se cargaron los de la web. Klim solo existe en el prototipo y quedó fuera de venta. |
| D014 | Por confirmar | Costos y recetas cargados desde el prototipo como costo de referencia por porción. Rellenos y frostings están por porción, no en gramos. Unidades de los insumos de la lista de compras son supuestas. |
| D015 | Pendiente | Reglas de empaque (D005): no se cargó ninguna; el sistema solo sugiere caja si la capacidad coincide exactamente. |
