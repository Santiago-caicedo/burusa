# Burusa Management — instrucciones permanentes

## Estado actual (2026-12-23)
El propietario autorizó construir el sistema completo de una vez. Ya existe el código en `apps/`. Decisiones vigentes que sustituyen lo que diga el resto de este archivo: PostgreSQL desde el inicio (no SQLite), CSS propio con la identidad de la web de Burusa (no Bootstrap), una app por módulo con sus modelos, vistas y servicios. Ver `docs/DECISIONES.md` y `docs/ESTADO_PROYECTO.md`.

## Misión y alcance
Desarrolla un sistema web administrativo local para Burusa Cookies. No es una tienda pública ni una aplicación con IA integrada. La versión 1 incluye inventario, recetas versionadas, transformación/producción, empaques, pedidos y reservas, clientes, compras, pagos, costos, rentabilidad, capacidad y dashboard. Excluye las mejoras del apartado 6.4 original (ver contexto), salvo controles técnicos imprescindibles. Despliegue posterior a validación local y autorización del propietario.

## Antes de trabajar
- Lee `docs/CONTEXTO_PROYECTO.md` al iniciar una fase, y `docs/ESTADO_PROYECTO.md` y `docs/DECISIONES.md` al comenzar cada sesión. Lee `data/README.md` antes de importar datos.
- No implementes nada hasta recibir aprobación explícita de la fase y su plan. Si se pide planificación, no edites código ni instales dependencias.
- No inventes recetas, precios, rendimientos, stock, empaques, costos o políticas. Los ejemplos son ficticios; identifica datos pendientes. Las decisiones confirmadas por el propietario prevalecen sobre propuestas, registrándolas.
- Trabaja únicamente en este repositorio. Comunica en español, código y nombres técnicos en inglés, interfaz en español colombiano.

## Arquitectura
- Monolito modular Django 5.2 LTS (parche vigente compatible), Python 3.12/3.13, Django templates, Bootstrap, JavaScript/HTMX solo si aporta valor, Chart.js. SQLite local de un operador; PostgreSQL antes de uso concurrente/despliegue. No React, microservicios ni API externa sin autorización.
- Modelos relacionales, migraciones versionadas, servicios explícitos de dominio. Vistas/formularios no calculan ni mutan stock por su cuenta. Usa ORM, validación de servidor, autenticación y CSRF; no ocultes errores.
- Unidades canónicas g, ml, und.; cantidades enteras escaladas o Decimal con precisión documentada; dinero COP sin float. No conviertas masa a volumen sin factor específico aprobado.
- Stock físico = suma de movimientos confirmados; disponible = físico − reservas activas. Si mantienes saldo cacheado, reconcílialo en la misma transacción. Nunca edites ni borres movimientos históricos para corregirlos; registra reversos/ajustes trazables.
- Toda operación de stock/estado es atómica, idempotente y validada. Usa restricciones únicas por evento lógico, controles de saldo y reserva, y estrategia de concurrencia compatible con la BD. SQLite no ofrece bloqueo de filas con select_for_update; no pretendas que lo hace. Prueba PostgreSQL antes de multiusuario.
- Compra no equivale a transformación. Bolsa sin sticker + sticker pequeño → bolsa preparada; no vuelvas a descontar sticker al usarla. Masa y ganache se transforman de materias primas a preparaciones, sin doble consumo. Empaques individuales y empaques por pedido son distintos.
- Reserva al confirmar pedido/pago según política aprobada; consumo físico al confirmar producción y empaque/despacho según lo realmente utilizado; finalización no descuenta de nuevo. Cancelar libera lo no utilizado, nunca repone ingredientes ficticiamente. Guarda versión de receta, plan de empaque, precio y costo históricos.
- No permitas stock físico o disponible negativo. Bloquea operaciones incompletas; informa faltantes. No hagas movimientos automáticos desde señales opacas.

## Método de ejecución
1. Lee contexto y estado, inspecciona Git, identifica dependencias y pendientes.
2. Propón alcance, archivos, modelo/migraciones, riesgos, pruebas y criterios de aceptación; espera aprobación.
3. Implementa cambios pequeños y revisables. Añade pruebas de éxito, error, rollback, repetición y límites. No alteres pruebas para esconder defectos.
4. Ejecuta las comprobaciones reales (Django check, test, migraciones y lint según herramientas instaladas); pruebas de navegador cuando afecte UI. Informa comandos y resultados reales, no supongas que pasaron.
5. Actualiza estado y decisiones, entrega pasos para verificar manualmente y propone commit. No avances de fase sin autorización.

## Seguridad y datos
- No publiques, despliegues, hagas push, borres BD, migres datos reales, ejecutes comandos destructivos ni cambies permisos sin autorización explícita. Nunca desactives seguridad para hacer pasar pruebas.
- Mantén .env, bases de datos, datos reales, archivos privados, copias y secretos fuera de Git. Usa fixtures sintéticas y .env.example sin secretos. No envíes datos a servicios externos sin aprobación. Claude Code usa un servicio de IA remoto aunque la app sea local.
- Usa Git privado y backups locales verificables desde el piloto; restauración probada. No implementes gestión avanzada de backups en UI en V1.
- No declares una versión perfecta o lista para producción sin evidencia de criterios satisfechos y validación del usuario.
