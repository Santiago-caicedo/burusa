# Burusa ERP

Sistema administrativo de Burusa Cookies: pedidos, clientes, sabores y recetas, producción, inventario, empaques, compras y finanzas. Django 5.2 + PostgreSQL.

## Arrancar

```powershell
venv\Scripts\activate
python manage.py migrate
python manage.py setup_burusa   # administrador y catálogo inicial (solo la primera vez)
python manage.py runserver
```

Usuario y clave del primer administrador: `ADMIN_USERNAME` y `ADMIN_PASSWORD` en `.env`. La conexión a PostgreSQL, `ALLOWED_HOSTS` y demás también están en `.env` (`.env.example` es la plantilla sin secretos).

## Estructura

Cada app en `apps/` tiene sus modelos, formularios, vistas, URLs y, cuando hay reglas de negocio, `services.py`.

| App | Qué hace |
|---|---|
| `core` | Piezas comunes: filtros de plantilla, periodos, mixins, carga inicial |
| `accounts` | Usuarios con rol administrador u operador |
| `inventory` | Artículos, presentaciones, movimientos inmutables, saldos y reservas |
| `recipes` | Sabores y recetas versionadas (galletas y preparaciones), costo estimado |
| `production` | Producción y transformaciones: consume insumos y genera producto |
| `packaging` | Reglas para sugerir empaque por pedido |
| `customers` | Clientes |
| `orders` | Pedidos, estados, reservas, pagos y comanda |
| `purchases` | Compras y proveedores; dan entrada al inventario |
| `finance` | Gastos, saldos por cuenta, resultado y márgenes |
| `dashboard` | Inicio con indicadores y cálculo de capacidad |

Regla central: el inventario solo se modifica desde `apps/inventory/services.py`. Las vistas nunca tocan saldos.

## Pruebas

```powershell
python manage.py test apps
```
