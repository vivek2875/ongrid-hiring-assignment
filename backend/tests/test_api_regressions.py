import json
import os
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pymysql
from dotenv import dotenv_values


BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DATABASE = os.getenv("ONGRID_TEST_DATABASE")


class ApiRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not TEST_DATABASE or not re.fullmatch(r"expense_tracker_test_[A-Za-z0-9_]+", TEST_DATABASE):
            raise RuntimeError(
                "set ONGRID_TEST_DATABASE to a dedicated name such as expense_tracker_test_qa"
            )
        values = dotenv_values(BACKEND_DIR / ".env")
        if not values.get("MYSQL_PASSWORD"):
            raise RuntimeError("backend/.env with MYSQL_PASSWORD is required for integration tests")

        connection = pymysql.connect(
            host=values.get("MYSQL_HOST", "127.0.0.1"),
            port=int(values.get("MYSQL_PORT", "3306")),
            user=values.get("MYSQL_USER", "root"),
            password=values["MYSQL_PASSWORD"],
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{TEST_DATABASE}`")
            connection.commit()
        finally:
            connection.close()

        os.environ.update({key: value for key, value in values.items() if value is not None})
        os.environ["MYSQL_DATABASE"] = TEST_DATABASE
        sys.path.insert(0, str(BACKEND_DIR))
        from app import app
        from models import Category, Expense, db

        cls.app = app
        cls.Category = Category
        cls.Expense = Expense
        cls.db = db
        with cls.app.app_context():
            cls.db.drop_all()
            cls.db.create_all()

    def setUp(self):
        with self.app.app_context():
            self.Expense.query.delete()
            self.Category.query.delete()
            self.db.session.commit()
        self.client = self.app.test_client()
        self.category_id = self.create_category("Food")

    def request(self, path, method="get", payload=None):
        response = getattr(self.client, method)(path, json=payload)
        return response.status_code, response.get_json()

    def create_category(self, name):
        status, body = self.request("/api/categories", "post", {"name": name})
        self.assertEqual(status, 201)
        return body["id"]

    def create_expense(self, amount, description="expense", expense_date="2026-12-01"):
        status, body = self.request(
            "/api/expenses",
            "post",
            {
                "category_id": self.category_id,
                "amount": amount,
                "description": description,
                "expense_date": expense_date,
            },
        )
        self.assertEqual(status, 201)
        return body["id"]

    def test_pagination_and_soft_deletes(self):
        self.assertEqual(self.request("/api/expenses")[1]["total"], 0)
        ids = [self.create_expense(f"{index}.00", f"expense-{index}") for index in range(1, 22)]
        status, page_one = self.request("/api/expenses?page=1&per_page=10")
        self.assertEqual(status, 200)
        self.assertEqual(page_one["total"], 21)
        self.assertEqual([item["id"] for item in page_one["items"]], ids[:10:-1])
        self.assertEqual(len(self.request("/api/expenses?page=2&per_page=10")[1]["items"]), 10)
        self.assertEqual(len(self.request("/api/expenses?page=3&per_page=10")[1]["items"]), 1)

        status, _ = self.request(f"/api/expenses/{ids[-1]}", "delete")
        self.assertEqual(status, 200)
        status, listed = self.request("/api/expenses?page=1&per_page=50")
        self.assertEqual(status, 200)
        self.assertEqual(listed["total"], 20)
        self.assertNotIn(ids[-1], [item["id"] for item in listed["items"]])

    def test_reports_use_chart_contract_and_exclude_deleted_expenses(self):
        first = self.create_expense("12.50", "food")
        self.create_expense("7.50", "food-2")
        status, _ = self.request(f"/api/expenses/{first}", "delete")
        self.assertEqual(status, 200)

        status, monthly = self.request("/api/reports/monthly?year=2026&month=12")
        self.assertEqual(status, 200)
        self.assertEqual(monthly["category_totals_for_chart"], [{"name": "Food", "value": 7.5}])
        status, trend = self.request("/api/reports/monthly-trend")
        self.assertEqual(status, 200)
        self.assertTrue(all(set(row) == {"month", "total"} for row in trend["monthly_series"]))

    def test_validation_and_decimal_precision(self):
        invalid_cases = [
            ("/api/expenses?page=abc", "get", None),
            ("/api/expenses?page=0", "get", None),
            ("/api/reports/monthly?year=2026&month=13", "get", None),
            ("/api/expenses", "post", {"category_id": "x", "amount": "1.00", "expense_date": "2026-12-01"}),
            ("/api/expenses", "post", {"category_id": self.category_id, "amount": "1.999", "expense_date": "2026-12-01"}),
            ("/api/expenses", "post", {"category_id": self.category_id, "amount": "1.00", "expense_date": "bad-date"}),
        ]
        for path, method, payload in invalid_cases:
            status, body = self.request(path, method, payload)
            self.assertEqual(status, 400)
            self.assertIn("error", body)

    def test_category_with_expenses_cannot_be_deleted(self):
        self.create_expense("1.00")
        status, body = self.request(f"/api/categories/{self.category_id}", "delete")
        self.assertEqual(status, 409)
        self.assertEqual(body["error"], "cannot delete a category with expenses")

        empty_category = self.create_category("Empty")
        status, body = self.request(f"/api/categories/{empty_category}", "delete")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})

    def test_database_url_escapes_reserved_password_characters(self):
        from config import database_uri

        with patch.dict(os.environ, {"MYSQL_PASSWORD": "pa:ss@word/#?"}):
            rendered = database_uri().render_as_string(hide_password=False)
        self.assertIn("pa%3Ass%40word%2F%23%3F@", rendered)


if __name__ == "__main__":
    unittest.main()
