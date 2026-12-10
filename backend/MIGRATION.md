# Amount migration

`schema.sql` creates new installations with `expense.amount DECIMAL(12,2)`.
Existing installations created with the original `VARCHAR(32)` column must be
migrated explicitly; `db.create_all()` does not alter existing columns.

1. Back up the database.
2. Run `python migrate_amount_to_decimal.py` from `backend/` with the usual
   `.env` present.
3. The script only changes a `VARCHAR` column when every existing amount is a
   non-negative number with at most two decimal places. It otherwise exits
   with the affected IDs and changes nothing.
4. Investigate and correct invalid financial records through the approved data
   remediation process, then rerun the script.

During local baseline testing only, fixture ID 12 (`description=invalid-amount`,
value `abc`) was intentionally normalized to `0.01` before the migration. That
was a controlled test fixture, not an automatic migration rule. The migration
script never normalizes, deletes, or silently rounds real-world records.

## Regression test database

The integration tests require an explicit, dedicated database name to prevent
accidental use of development data. For example, run:

`$env:ONGRID_TEST_DATABASE = 'expense_tracker_test_qa'; python -m unittest discover -s tests -v`

The test suite creates and resets only that explicitly named database. Never
point it at `expense_tracker` or a database containing user data.
