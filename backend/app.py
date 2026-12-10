"""
Expense Tracker API — Flask + MySQL.
"""
from datetime import date
from calendar import monthrange
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import os

from flask import Flask, jsonify, request
from flask_cors import CORS

from config import Config
from models import db, Category, Expense


MONEY_PLACES = Decimal("0.01")


def error(message, status=400):
    return jsonify({"error": message}), status


def parse_positive_int(value, field):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be an integer")
    if parsed < 1:
        raise ValueError(f"{field} must be at least 1")
    return parsed


def parse_expense_date(value):
    if not isinstance(value, str):
        raise ValueError("expense_date must be YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError("expense_date must be YYYY-MM-DD")


def parse_amount(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError("amount must be a valid number")
    if not amount.is_finite() or amount <= 0:
        raise ValueError("amount must be greater than zero")
    if amount.as_tuple().exponent < -2:
        raise ValueError("amount must have at most two decimal places")
    return amount.quantize(MONEY_PLACES, rounding=ROUND_HALF_UP)


def serialize_expense(expense):
    return {
        "id": expense.id,
        "category_id": expense.category_id,
        "category_name": expense.category.name if expense.category else "",
        "amount": format(expense.amount, ".2f"),
        "description": expense.description or "",
        "expense_date": expense.expense_date.isoformat(),
    }


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    CORS(app)

    with app.app_context():
        db.create_all()

    @app.route("/api/categories", methods=["GET"])
    def list_categories():
        rows = Category.query.order_by(Category.name).all()
        return jsonify([{"id": c.id, "name": c.name} for c in rows])

    @app.route("/api/categories", methods=["POST"])
    def create_category():
        data = request.get_json() or {}
        name = (data.get("name") or "").strip()
        if not name:
            return error("name required")
        if len(name) > 128:
            return error("name must be 128 characters or fewer")
        if Category.query.filter_by(name=name).first():
            return jsonify({"error": "exists"}), 409
        c = Category(name=name)
        db.session.add(c)
        db.session.commit()
        return jsonify({"id": c.id, "name": c.name}), 201

    @app.route("/api/categories/<int:cid>", methods=["DELETE"])
    def delete_category(cid):
        c = db.session.get(Category, cid)
        if not c:
            return error("not found", 404)
        if Expense.query.filter_by(category_id=cid).first():
            return error("cannot delete a category with expenses", 409)
        db.session.delete(c)
        db.session.commit()
        return jsonify({"ok": True})

    @app.route("/api/expenses", methods=["GET"])
    def list_expenses():
        try:
            page = parse_positive_int(request.args.get("page", 1), "page")
            per_page = parse_positive_int(request.args.get("per_page", 10), "per_page")
        except ValueError as exc:
            return error(str(exc))
        per_page = min(per_page, 50)
        offset = (page - 1) * per_page
        q = Expense.query.filter(Expense.is_deleted == 0)
        rows = q.order_by(Expense.expense_date.desc(), Expense.id.desc()).offset(offset).limit(per_page).all()
        total = q.count()
        return jsonify(
            {
                "items": [serialize_expense(e) for e in rows],
                "page": page,
                "per_page": per_page,
                "total": total,
            }
        )

    @app.route("/api/expenses", methods=["POST"])
    def create_expense():
        data = request.get_json() or {}
        category_id = data.get("category_id")
        amount = data.get("amount")
        description = data.get("description") or ""
        expense_date = data.get("expense_date")
        if category_id is None or amount is None or not expense_date:
            return error("category_id, amount, expense_date required")
        try:
            category_id = parse_positive_int(category_id, "category_id")
            amount = parse_amount(amount)
            expense_date = parse_expense_date(expense_date)
        except ValueError as exc:
            return error(str(exc))
        if not db.session.get(Category, category_id):
            return error("invalid category")
        e = Expense(
            category_id=category_id,
            amount=amount,
            description=str(description)[:512],
            expense_date=expense_date,
        )
        db.session.add(e)
        db.session.commit()
        return (
            jsonify(serialize_expense(e)),
            201,
        )

    @app.route("/api/expenses/<int:eid>", methods=["DELETE"])
    def delete_expense(eid):
        e = db.session.get(Expense, eid)
        if not e:
            return error("not found", 404)
        e.is_deleted = 1
        db.session.commit()
        return jsonify({"ok": True})

    @app.route("/api/reports/monthly", methods=["GET"])
    def report_monthly():
        today = date.today()
        try:
            year = parse_positive_int(request.args.get("year", today.year), "year")
            month = parse_positive_int(request.args.get("month", today.month), "month")
        except ValueError as exc:
            return error(str(exc))
        if month > 12:
            return error("month must be between 1 and 12")
        start = date(year, month, 1)
        last_day = monthrange(year, month)[1]
        end = date(year, month, last_day)
        active = Expense.query.filter(
            Expense.expense_date >= start,
            Expense.expense_date <= end,
            Expense.is_deleted == 0,
        ).all()
        by_cat = {}
        for e in active:
            key = e.category_id
            if key not in by_cat:
                by_cat[key] = {"category_id": key, "category_name": e.category.name if e.category else "", "total": Decimal("0.00")}
            by_cat[key]["total"] += e.amount
        series = [
            {"category_name": v["category_name"], "total": float(v["total"])}
            for v in by_cat.values()
        ]
        return jsonify(
            {
                "year": year,
                "month": month,
                "by_category": series,
                "category_totals_for_chart": [{"name": x["category_name"], "value": x["total"]} for x in series],
            }
        )

    @app.route("/api/reports/monthly-trend", methods=["GET"])
    def report_monthly_trend():
        now = date.today()
        buckets = []
        for i in range(5, -1, -1):
            total_months = now.year * 12 + now.month - 1 - i
            y, m = total_months // 12, total_months % 12 + 1
            start = date(y, m, 1)
            last = monthrange(y, m)[1]
            ed = date(y, m, last)
            rows = Expense.query.filter(
                Expense.expense_date >= start,
                Expense.expense_date <= ed,
                Expense.is_deleted == 0,
            ).all()
            total = sum((x.amount for x in rows), Decimal("0.00"))
            buckets.append({"month": f"{y}-{m:02d}", "total": float(total)})
        return jsonify({"monthly_series": buckets})

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=os.getenv("FLASK_DEBUG") == "1")
