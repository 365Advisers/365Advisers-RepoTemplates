import unittest
from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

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
        if "COUNT(1)" not in self.last_query:
            raise AssertionError("fetchone called for non-count query")
        return (self.total,)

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


class InvoicesPagedContractTests(unittest.TestCase):
    @patch.object(billing_app, "ensure_billing_schema")
    @patch.object(billing_app, "require_sql_connection_string", return_value="Driver=Fake;")
    def test_has_more_true_when_more_items_exist(self, _require_sql, _ensure_schema):
        rows = [make_invoice_row("inv-1", "Adventure Works", "499.99", "paid")]
        fake_cursor = FakeCursor(total=3, rows=rows)

        with patch.object(billing_app, "pyodbc", FakePyodbc(fake_cursor)):
            response = billing_app.list_invoices_paged(limit=1, offset=0)

        self.assertEqual(response.total, 3)
        self.assertEqual(response.limit, 1)
        self.assertEqual(response.offset, 0)
        self.assertTrue(response.has_more)
        self.assertEqual(len(response.items), 1)

    @patch.object(billing_app, "ensure_billing_schema")
    @patch.object(billing_app, "require_sql_connection_string", return_value="Driver=Fake;")
    def test_has_more_false_when_page_reaches_total(self, _require_sql, _ensure_schema):
        rows = [make_invoice_row("inv-2", "Northwind Traders", "875.25", "paid")]
        fake_cursor = FakeCursor(total=2, rows=rows)

        with patch.object(billing_app, "pyodbc", FakePyodbc(fake_cursor)):
            response = billing_app.list_invoices_paged(limit=1, offset=1)

        self.assertEqual(response.total, 2)
        self.assertFalse(response.has_more)

    @patch.object(billing_app, "ensure_billing_schema")
    @patch.object(billing_app, "require_sql_connection_string", return_value="Driver=Fake;")
    def test_filters_are_applied_to_count_and_page_queries(self, _require_sql, _ensure_schema):
        fake_cursor = FakeCursor(total=0, rows=[])

        with patch.object(billing_app, "pyodbc", FakePyodbc(fake_cursor)):
            response = billing_app.list_invoices_paged(
                limit=2,
                offset=0,
                status="paid",
                customer_name="Acme",
            )

        self.assertEqual(response.total, 0)
        self.assertFalse(response.has_more)
        self.assertEqual(len(fake_cursor.calls), 2)
        self.assertEqual(fake_cursor.calls[0][1], ("paid", "%Acme%"))
        self.assertEqual(fake_cursor.calls[1][1], ("paid", "%Acme%"))

    @patch.object(billing_app, "ensure_billing_schema")
    @patch.object(billing_app, "require_sql_connection_string", return_value="Driver=Fake;")
    def test_invalid_status_returns_http_400(self, _require_sql, _ensure_schema):
        with self.assertRaises(HTTPException) as ctx:
            billing_app.list_invoices_paged(status="draft")

        self.assertEqual(ctx.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
