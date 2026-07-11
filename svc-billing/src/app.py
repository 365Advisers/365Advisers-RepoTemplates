import os
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

try:
    import pyodbc
except ImportError:  # pragma: no cover - optional at runtime during local dev
    pyodbc = None


app = FastAPI(title="365 Advisers Billing Service")


class InvoiceCreateRequest(BaseModel):
    customer_name: str
    amount: Decimal
    currency: str = "USD"
    due_date: str | None = None


class InvoiceResponse(BaseModel):
    invoice_id: str
    customer_name: str
    amount: Decimal
    currency: str
    status: str
    due_date: str | None
    created_at: str


class InvoiceStatusUpdateRequest(BaseModel):
    status: str


class InvoicePageResponse(BaseModel):
    items: list[InvoiceResponse]
    total: int
    limit: int
    offset: int
    has_more: bool


ALLOWED_INVOICE_STATUSES = {"issued", "paid", "overdue", "cancelled"}

ALLOWED_STATUS_TRANSITIONS = {
    "issued": {"paid", "overdue", "cancelled"},
    "overdue": {"paid", "cancelled"},
    "paid": set(),
    "cancelled": set(),
}


def build_sql_connection_string() -> str | None:
    connection_string = os.getenv("SQL_CONNECTION_STRING")
    if connection_string:
        return connection_string

    server = os.getenv("SQL_SERVER_FQDN")
    database = os.getenv("SQL_DATABASE_NAME")
    username = os.getenv("SQL_USERNAME")
    password = os.getenv("SQL_PASSWORD")

    if not all([server, database, username, password]):
        return None

    return (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER=tcp:{server},1433;"
        f"DATABASE={database};"
        f"UID={username};"
        f"PWD={password};"
        "Encrypt=yes;"
        "TrustServerCertificate=no;"
        "Connection Timeout=5;"
    )


def check_sql_connectivity() -> dict[str, str]:
    connection_string = build_sql_connection_string()

    if not connection_string:
        return {"status": "not_configured"}

    if pyodbc is None:
        return {"status": "unavailable", "reason": "pyodbc_not_installed"}

    try:
        with pyodbc.connect(connection_string) as connection:
            cursor = connection.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return {"status": "healthy"}
    except Exception as exc:
        return {"status": "unhealthy", "reason": type(exc).__name__}


def ensure_billing_schema() -> None:
    connection_string = build_sql_connection_string()
    if not connection_string or pyodbc is None:
        return

    create_table_sql = """
IF OBJECT_ID('dbo.Invoices', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Invoices (
        InvoiceId NVARCHAR(50) NOT NULL PRIMARY KEY,
        CustomerName NVARCHAR(200) NOT NULL,
        Amount DECIMAL(18,2) NOT NULL,
        Currency NVARCHAR(10) NOT NULL,
        Status NVARCHAR(30) NOT NULL,
        DueDate DATE NULL,
        CreatedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
    );
END
"""

    with pyodbc.connect(connection_string) as connection:
        cursor = connection.cursor()
        cursor.execute(create_table_sql)
        connection.commit()


def require_sql_connection_string() -> str:
    connection_string = build_sql_connection_string()
    if not connection_string:
        raise HTTPException(status_code=503, detail="SQL is not configured")
    if pyodbc is None:
        raise HTTPException(status_code=503, detail="SQL driver unavailable")
    return connection_string


def serialize_invoice_row(row: Any) -> InvoiceResponse:
    due_date = row.DueDate.isoformat() if row.DueDate is not None else None
    created_at = row.CreatedAt.isoformat() if row.CreatedAt is not None else datetime.utcnow().isoformat()
    return InvoiceResponse(
        invoice_id=row.InvoiceId,
        customer_name=row.CustomerName,
        amount=Decimal(str(row.Amount)),
        currency=row.Currency,
        status=row.Status,
        due_date=due_date,
        created_at=created_at,
    )


@app.get("/")
def read_root():
    sql_state = check_sql_connectivity()
    return {
        "message": "365 Advisers Billing Service",
        "status": "ok",
        "sql": sql_state,
    }


@app.get("/health")
def health():
    sql_state = check_sql_connectivity()
    if sql_state.get("status") == "unhealthy":
        return {"status": "degraded", "sql": sql_state}
    return {"status": "healthy", "sql": sql_state}


@app.post("/invoices", response_model=InvoiceResponse)
def create_invoice(payload: InvoiceCreateRequest):
    connection_string = require_sql_connection_string()
    ensure_billing_schema()

    invoice_id = str(uuid4())
    due_date = payload.due_date

    insert_sql = """
INSERT INTO dbo.Invoices (InvoiceId, CustomerName, Amount, Currency, Status, DueDate)
VALUES (?, ?, ?, ?, ?, ?)
"""

    select_sql = """
SELECT InvoiceId, CustomerName, Amount, Currency, Status, DueDate, CreatedAt
FROM dbo.Invoices
WHERE InvoiceId = ?
"""

    with pyodbc.connect(connection_string) as connection:
        cursor = connection.cursor()
        cursor.execute(
            insert_sql,
            invoice_id,
            payload.customer_name,
            str(payload.amount),
            payload.currency,
            "issued",
            due_date,
        )
        connection.commit()
        cursor.execute(select_sql, invoice_id)
        row = cursor.fetchone()

    if row is None:
        raise HTTPException(status_code=500, detail="Invoice was not persisted")

    return serialize_invoice_row(row)


@app.get("/invoices", response_model=list[InvoiceResponse])
def list_invoices(
    limit: int = 50,
    offset: int = 0,
    status: str | None = None,
    customer_name: str | None = None,
):
    connection_string = require_sql_connection_string()
    ensure_billing_schema()

    safe_limit = max(1, min(limit, 200))
    safe_offset = max(0, min(offset, 10000))

    where_clauses: list[str] = []
    params: list[Any] = []

    if status:
        normalized_status = status.strip().lower()
        if normalized_status not in ALLOWED_INVOICE_STATUSES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid status '{status}'. Allowed: {sorted(ALLOWED_INVOICE_STATUSES)}",
            )
        where_clauses.append("Status = ?")
        params.append(normalized_status)

    if customer_name:
        where_clauses.append("CustomerName LIKE ?")
        params.append(f"%{customer_name.strip()}%")

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    query = f"""
SELECT InvoiceId, CustomerName, Amount, Currency, Status, DueDate, CreatedAt
FROM dbo.Invoices
{where_sql}
ORDER BY CreatedAt DESC, InvoiceId DESC
OFFSET {safe_offset} ROWS
FETCH NEXT {safe_limit} ROWS ONLY
"""

    with pyodbc.connect(connection_string) as connection:
        cursor = connection.cursor()
        cursor.execute(query, *params)
        rows = cursor.fetchall()

    return [serialize_invoice_row(row) for row in rows]


@app.get("/invoices/paged", response_model=InvoicePageResponse)
def list_invoices_paged(
    limit: int = 50,
    offset: int = 0,
    status: str | None = None,
    customer_name: str | None = None,
):
    connection_string = require_sql_connection_string()
    ensure_billing_schema()

    safe_limit = max(1, min(limit, 200))
    safe_offset = max(0, min(offset, 10000))

    where_clauses: list[str] = []
    params: list[Any] = []

    if status:
        normalized_status = status.strip().lower()
        if normalized_status not in ALLOWED_INVOICE_STATUSES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid status '{status}'. Allowed: {sorted(ALLOWED_INVOICE_STATUSES)}",
            )
        where_clauses.append("Status = ?")
        params.append(normalized_status)

    if customer_name:
        where_clauses.append("CustomerName LIKE ?")
        params.append(f"%{customer_name.strip()}%")

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    count_query = f"""
SELECT COUNT(1)
FROM dbo.Invoices
{where_sql}
"""

    page_query = f"""
SELECT InvoiceId, CustomerName, Amount, Currency, Status, DueDate, CreatedAt
FROM dbo.Invoices
{where_sql}
ORDER BY CreatedAt DESC, InvoiceId DESC
OFFSET {safe_offset} ROWS
FETCH NEXT {safe_limit} ROWS ONLY
"""

    with pyodbc.connect(connection_string) as connection:
        cursor = connection.cursor()
        cursor.execute(count_query, *params)
        total = int(cursor.fetchone()[0])
        cursor.execute(page_query, *params)
        rows = cursor.fetchall()

    items = [serialize_invoice_row(row) for row in rows]
    has_more = safe_offset + len(items) < total

    return InvoicePageResponse(
        items=items,
        total=total,
        limit=safe_limit,
        offset=safe_offset,
        has_more=has_more,
    )


@app.get("/invoices/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(invoice_id: str):
    connection_string = require_sql_connection_string()
    ensure_billing_schema()

    query = """
SELECT InvoiceId, CustomerName, Amount, Currency, Status, DueDate, CreatedAt
FROM dbo.Invoices
WHERE InvoiceId = ?
"""

    with pyodbc.connect(connection_string) as connection:
        cursor = connection.cursor()
        cursor.execute(query, invoice_id)
        row = cursor.fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Invoice not found")

    return serialize_invoice_row(row)


@app.put("/invoices/{invoice_id}/status", response_model=InvoiceResponse)
def update_invoice_status(invoice_id: str, payload: InvoiceStatusUpdateRequest):
    connection_string = require_sql_connection_string()
    ensure_billing_schema()

    new_status = payload.status.strip().lower()
    if new_status not in ALLOWED_INVOICE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status '{payload.status}'. Allowed: {sorted(ALLOWED_INVOICE_STATUSES)}",
        )

    select_sql = """
SELECT InvoiceId, CustomerName, Amount, Currency, Status, DueDate, CreatedAt
FROM dbo.Invoices
WHERE InvoiceId = ?
"""

    update_sql = """
UPDATE dbo.Invoices
SET Status = ?
WHERE InvoiceId = ?
"""

    with pyodbc.connect(connection_string) as connection:
        cursor = connection.cursor()
        cursor.execute(select_sql, invoice_id)
        current_row = cursor.fetchone()

        if current_row is None:
            raise HTTPException(status_code=404, detail="Invoice not found")

        current_status = str(current_row.Status).lower()
        if new_status != current_status and new_status not in ALLOWED_STATUS_TRANSITIONS.get(current_status, set()):
            raise HTTPException(
                status_code=409,
                detail=f"Transition '{current_status}' -> '{new_status}' is not allowed",
            )

        cursor.execute(update_sql, new_status, invoice_id)
        connection.commit()
        cursor.execute(select_sql, invoice_id)
        row = cursor.fetchone()

    if row is None:
        raise HTTPException(status_code=500, detail="Invoice status update failed")

    return serialize_invoice_row(row)
