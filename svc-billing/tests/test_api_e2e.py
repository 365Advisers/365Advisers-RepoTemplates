import unittest
from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from src import app as billing_app


class FakeCursor:
    def __init__(self, total, rows):
        self.total = total
        self.rows = rows
        self.calls = []
        self.last_query = ""

    def execute(self, query, *params):
        self.last_query = query
        self.calls.append((query, params))

    def fetchone(self):
        if "COUNT(1)" in self.last_query:
            return (self.total,)
        return None

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def cursor(self):
        return self._cursor


class FakePyodbc:
    def __init__(self, cursor):
        self.cursor = cursor

    def connect(self, _connection_string):
        return FakeConnection(self.cursor)


def make_invoice_row(invoice_id, customer_name, amount, status):
    return SimpleNamespace(
        InvoiceId=invoice_id,
        CustomerName=customer_name,
        Amount=amount,
        Currency="USD",
        Status=status,
        DueDate=date(2026, 8, 30),
        CreatedAt=datetime(2026, 7, 10, 23, 48, 42),
    )


class InvoicesPagedE2ETests(unittest.TestCase):
    @patch.object(billing_app, "ensure_billing_schema")
    @patch.object(billing_app, "require_sql_connection_string", return_value="Driver=Fake;")
    def test_get_invoices_paged_returns_metadata_shape(self, _require_sql, _ensure_schema):
        rows = [make_invoice_row("inv-1", "Adventure Works", "499.99", "paid")]
        fake_cursor = FakeCursor(total=3, rows=rows)

        with patch.object(billing_app, "pyodbc", FakePyodbc(fake_cursor)):
            client = TestClient(billing_app.app)
            response = client.get("/invoices/paged", params={"limit": 1, "offset": 0})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["total"], 3)
        self.assertEqual(payload["limit"], 1)
        self.assertEqual(payload["offset"], 0)
        self.assertTrue(payload["has_more"])
        self.assertEqual(len(payload["items"]), 1)

    @patch.object(billing_app, "ensure_billing_schema")
    @patch.object(billing_app, "require_sql_connection_string", return_value="Driver=Fake;")
    def test_get_invoices_paged_applies_filters_and_no_more_pages(self, _require_sql, _ensure_schema):
        rows = [
            make_invoice_row("inv-1", "Adventure Works", "499.99", "paid"),
            make_invoice_row("inv-2", "Northwind Traders", "875.25", "paid"),
        ]
        fake_cursor = FakeCursor(total=2, rows=rows)

        with patch.object(billing_app, "pyodbc", FakePyodbc(fake_cursor)):
            client = TestClient(billing_app.app)
            response = client.get(
                "/invoices/paged",
                params={"status": "paid", "customer_name": "Acme", "limit": 2, "offset": 0},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["total"], 2)
        self.assertFalse(payload["has_more"])
        self.assertEqual(fake_cursor.calls[0][1], ("paid", "%Acme%"))
        self.assertEqual(fake_cursor.calls[1][1], ("paid", "%Acme%"))

    @patch.object(billing_app, "ensure_billing_schema")
    @patch.object(billing_app, "require_sql_connection_string", return_value="Driver=Fake;")
    def test_get_invoices_paged_invalid_status_returns_400(self, _require_sql, _ensure_schema):
        client = TestClient(billing_app.app)
        response = client.get("/invoices/paged", params={"status": "draft"})

        self.assertEqual(response.status_code, 400)
        payload = response.json()
        self.assertIn("Invalid status", payload["detail"])


if __name__ == "__main__":
    unittest.main()
