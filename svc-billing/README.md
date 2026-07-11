# svc-billing

Microservicio de facturación de ejemplo para 365 Advisers.

## Propósito

- Exponer un endpoint de salud para validación operativa
- Servir como base para el dominio de facturación
- Preparar la integración con servicios posteriores y bases de datos

## Configuración de SQL

La aplicación puede conectarse a Azure SQL mediante una de estas opciones:

- `SQL_CONNECTION_STRING`
- `SQL_SERVER_FQDN`, `SQL_DATABASE_NAME`, `SQL_USERNAME`, `SQL_PASSWORD`

Cuando estas variables no están definidas, el servicio sigue respondiendo, pero el campo `sql` en `/` y `/health` indicará que la base de datos no está configurada.

## Endpoints de facturación

- `POST /invoices`: crea una factura en SQL.
- `GET /invoices`: lista facturas recientes desde SQL (filtros opcionales `status`, `customer_name`, `limit`, `offset`).
- `GET /invoices/paged`: lista facturas con metadatos (`items`, `total`, `limit`, `offset`, `has_more`).
- `GET /invoices/{invoice_id}`: obtiene el detalle de una factura.
- `PUT /invoices/{invoice_id}/status`: actualiza estado (`issued`, `paid`, `overdue`, `cancelled`).

Ejemplo de payload para crear factura:

```json
{
	"customer_name": "Contoso Ltd",
	"amount": 1250.50,
	"currency": "USD",
	"due_date": "2026-08-15"
}
```

Ejemplo de payload para actualizar estado:

```json
{
	"status": "paid"
}
```

Ejemplo de respuesta para `GET /invoices/paged?limit=1&offset=0`:

```json
{
	"items": [
		{
			"invoice_id": "a5a54d98-5c1d-45df-b8be-1be74a8e1dc7",
			"customer_name": "Adventure Works",
			"amount": "499.99",
			"currency": "USD",
			"status": "paid",
			"due_date": "2026-08-30",
			"created_at": "2026-07-10T23:48:42.655919"
		}
	],
	"total": 3,
	"limit": 1,
	"offset": 0,
	"has_more": true
}
```

Ejemplo de respuesta para `GET /invoices/paged?status=paid&limit=2&offset=0`:

```json
{
	"items": [
		{
			"invoice_id": "a5a54d98-5c1d-45df-b8be-1be74a8e1dc7",
			"customer_name": "Adventure Works",
			"amount": "499.99",
			"currency": "USD",
			"status": "paid",
			"due_date": "2026-08-30",
			"created_at": "2026-07-10T23:48:42.655919"
		},
		{
			"invoice_id": "6ae34072-85d4-4204-b980-c7e26562a6a0",
			"customer_name": "Northwind Traders",
			"amount": "875.25",
			"currency": "USD",
			"status": "paid",
			"due_date": "2026-08-20",
			"created_at": "2026-07-09T23:53:46.247175"
		}
	],
	"total": 2,
	"limit": 2,
	"offset": 0,
	"has_more": false
}
```

Reglas de transición:

- `issued` -> `paid`, `overdue`, `cancelled`
- `overdue` -> `paid`, `cancelled`
- `paid` -> sin transiciones
- `cancelled` -> sin transiciones
