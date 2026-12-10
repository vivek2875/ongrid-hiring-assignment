"""Safely migrate expense.amount from VARCHAR to DECIMAL(12,2).

The migration refuses to change data when any existing amount is not a valid
non-negative two-decimal number. Resolve those records explicitly, with a
backup and business approval, before rerunning this script.
"""
import os
import re

import pymysql
from dotenv import load_dotenv


DATABASE = "expense_tracker"
VALID_AMOUNT = re.compile(r"^\d+(?:\.\d{1,2})?$")


def main():
    load_dotenv()
    database = os.getenv("MYSQL_DATABASE", DATABASE)
    connection = pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=database,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT DATA_TYPE FROM information_schema.COLUMNS
                WHERE table_schema = %s AND table_name = 'expense' AND column_name = 'amount'
                """,
                (database,),
            )
            column = cursor.fetchone()
            if not column:
                raise RuntimeError("expense.amount does not exist")
            if column[0].lower() == "decimal":
                print("expense.amount is already DECIMAL; no migration needed.")
                return
            if column[0].lower() != "varchar":
                raise RuntimeError(f"unsupported expense.amount type: {column[0]}")

            cursor.execute("SELECT id, amount FROM expense")
            invalid = [(row_id, amount) for row_id, amount in cursor.fetchall() if not VALID_AMOUNT.fullmatch(amount)]
            if invalid:
                identifiers = ", ".join(str(row_id) for row_id, _ in invalid)
                raise RuntimeError(
                    "refusing to alter amount because invalid rows exist: " + identifiers
                )

            cursor.execute("ALTER TABLE expense MODIFY amount DECIMAL(12,2) NOT NULL")
            print("expense.amount migrated to DECIMAL(12,2).")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
