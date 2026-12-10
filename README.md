# OnGrid Expense Tracker Assessment

An expense-tracking application with a React/Vite dashboard, a Flask JSON API, and MySQL persistence. This repository contains the completed assessment implementation, its safe decimal migration utility, and focused regression coverage.

## Original assignment instructions

1. Find **atleast 5 issues** in the code base (Frontend and/or Backend)
2. Record a video sharing your screen and turning on your video to explain how did you go about solving the assignment.
3. Submit this form - https://forms.gle/AK9U6VjnuDFRS7R36

### Evaluation Criteria

- How have you reached at the bugs?
- Quality of your solutions
- After resolving all the bugs, the dashboard should look something like this - https://drive.google.com/file/d/1s07a-L_rAT8OgFg28D3gp-stxJJUHdd2/view?usp=sharing

## Overview

The dashboard supports expense and category management, paginated expense history, monthly/yearly category reports, and a six-month spending trend. It treats money as fixed-point decimals and excludes soft-deleted expenses from operational and reporting views.

## Technology stack

- Frontend: React, Vite, Recharts
- Backend: Python, Flask, Flask-SQLAlchemy, Flask-CORS
- Database: MySQL Server 8.0+
- Tests: Python `unittest` and Node's built-in test runner

## Architecture and data flow

```text
React dashboard (http://127.0.0.1:5173)
        |  /api requests through Vite's development proxy
        v
Flask API (http://127.0.0.1:5001)
        |  SQLAlchemy validation, calculations, and queries
        v
MySQL expense_tracker database
```

The browser creates, reads, and soft-deletes expenses through the Flask API. The API validates JSON input, reads or writes MySQL rows, and returns paginated expense data plus report/chart aggregates. Vite proxies `/api` to the backend during local development.

## Prerequisites

Use Windows PowerShell and install:

- Python 3.12 or 3.13 (Python 3.14 was used for the verified local run, but 3.12/3.13 are the conservative choices for dependency compatibility).
- Node.js 24 LTS or a compatible current Node.js release, including npm.
- MySQL Server 8.0 or later. Download it from [MySQL Community Downloads](https://dev.mysql.com/downloads/mysql/).
- Git.

Confirm the tools are available:

```powershell
python --version
node --version
npm --version
mysql --version
git --version
```

## Windows setup

### 1. Clone and enter the project

```powershell
git clone https://github.com/<your-user>/ongrid-hiring-assignment.git
Set-Location .\ongrid-hiring-assignment
```

### 2. Initialize MySQL

Start the MySQL Server service, then run the supplied schema from the repository root. It creates the `expense_tracker` database and its tables.

```powershell
mysql -u root -p
```

At the MySQL prompt:

```sql
SOURCE backend/schema.sql;
SHOW DATABASES LIKE 'expense_tracker';
USE expense_tracker;
SHOW TABLES;
```

Do not run the schema against a database whose existing data you have not backed up.

### 3. Configure backend environment variables

Copy the template; `.env` is ignored by Git. Enter the MySQL credentials only in your local `backend/.env` file.

```powershell
Set-Location backend
Copy-Item .env.example .env
notepad .env
```

Example values (replace only the password locally):

```dotenv
MYSQL_USER=root
MYSQL_PASSWORD=your-local-password
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DATABASE=expense_tracker
FLASK_DEBUG=1
```

Never commit `.env` or paste its contents into issues, pull requests, or logs.

### 4. Install and start the backend

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

The API listens on `http://127.0.0.1:5001`.

### 5. Install and start the frontend

Open a second PowerShell window:

```powershell
Set-Location <repository-path>\frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. Keep both processes running during local development.

## Database migration

The application now stores `expense.amount` as `DECIMAL(12,2)`. Existing deployments that used the old `VARCHAR` column must follow [backend/MIGRATION.md](backend/MIGRATION.md) before deploying the changed schema.

The migration script deliberately stops when it finds invalid financial strings. It does not delete, coerce, round, or silently normalize real data. Back up first, review invalid rows, decide on their business treatment, then run:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe migrate_amount_to_decimal.py
```

The controlled assessment baseline fixture with `amount = 'abc'` was intentionally normalized to `0.01` only after an explicit test-data decision. That is not a general migration rule.

## Tests and verification

Backend tests use a dedicated database name beginning with `expense_tracker_test_`; they never target the application database. Configure the test database name in the shell before running them:

```powershell
Set-Location backend
$env:ONGRID_TEST_DATABASE = 'expense_tracker_test_qa'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
```

Run frontend tests and a production build:

```powershell
Set-Location frontend
$env:TZ = 'Asia/Kolkata'
npm test
npm run build
```

Check the working tree for whitespace errors:

```powershell
git diff --check
```

Verified during final QA: 5 backend regression tests passed, frontend regression tests passed, `pip check` passed, and the Vite production build passed. The build emits Vite's non-blocking large-chunk warning.

## Resolved defects

| # | Resolved issue |
| --- | --- |
| 1 | Trend-report API contract and six-month labels/values |
| 2 | Category-report chart data contract |
| 3 | Pagination skipping a record between pages |
| 4 | Soft-deleted expenses appearing in lists/reports/counts |
| 5 | Incorrect page total for a partial final page |
| 6 | String concatenation in expense totals |
| 7 | Inexact/unsafe amount storage and arithmetic |
| 8 | Invalid request parameters returning HTML 500 responses |
| 9 | Category deletion orphaning expense records |
| 10 | UTC date default differing from the user's local date |
| 11 | Password-unsafe MySQL connection URI construction |

Detailed evidence, reproduction paths, fixes, and verification results are in [BUG_FIXES.md](BUG_FIXES.md).

## Known limitations

- Expense editing is not implemented by the original UI/API.
- Category deletion has API protection; the current UI does not expose a delete-category control.
- Time-zone handling is covered with controlled `Asia/Kolkata` frontend tests; browser clock emulation was not available in the final manual run.
- This is a local-development deployment. Configure restrictive CORS, a production WSGI server, secret management, backups, and least-privilege database users before production use.

## Attribution and license

This remains the OnGrid hiring assignment repository created from the original upstream project. Assignment instructions and the MIT license are preserved. See [LICENSE](LICENSE) (Copyright © 2026 Raj Patel).
