# Verified bug fixes

This document records the eleven issues found during the baseline audit and verified after implementation. Results below are based on the saved baseline/final QA evidence, API assertions, controlled fixtures, and browser checks; they are not inferred from code alone.

## 1. Trend-report API contract mismatch — Critical

- **Affected files:** `backend/app.py`, `frontend/src/App.jsx`
- **Original behaviour / reproduction:** Load the six-month trend chart with expenses in the current and earlier months. The frontend expected a different object shape than the API returned, so chart labels/values were missing or incorrect.
- **Root cause:** Backend aggregate keys and the frontend chart transformation did not share a contract.
- **Implemented solution:** The API returns stable month/total data and the dashboard maps it consistently, including zero-value months.
- **Before → after:** Broken/misaligned trend data → six labelled monthly points with correct totals.
- **Verification:** Backend regression assertions plus browser dashboard inspection. **PASS.**

## 2. Category-report chart data mismatch — High

- **Affected files:** `backend/app.py`, `frontend/src/App.jsx`
- **Original behaviour / reproduction:** Create expenses in two categories and load the dashboard. The category chart read fields that did not match the report response.
- **Root cause:** The category aggregate response contract was inconsistent with Recharts input mapping.
- **Implemented solution:** Align aggregate field names and client-side mapping.
- **Before → after:** Missing/incorrect category values → category labels and totals render correctly.
- **Verification:** API regression test and browser chart check with controlled category data. **PASS.**

## 3. Pagination skips records — High

- **Affected files:** `backend/app.py`
- **Original behaviour / reproduction:** Create 11 active expenses, request page 1 then page 2 with a page size of 10, and compare IDs. One boundary record was skipped.
- **Root cause:** Offset calculation used the page number rather than `(page - 1) * page_size`.
- **Implemented solution:** Use the zero-based offset formula.
- **Before → after:** Gap between adjacent pages → contiguous, non-overlapping pages.
- **Verification:** Backend pagination assertions and browser checks at 0, 1, 10, 11, and 21 active expenses. **PASS.**

## 4. Soft-deleted expenses remain visible — High

- **Affected files:** `backend/app.py`
- **Original behaviour / reproduction:** Delete an expense then reload the list and reports. The row was marked deleted but included by some read/count/aggregate queries.
- **Root cause:** The `is_deleted = 0` predicate was not applied consistently.
- **Implemented solution:** Apply active-expense filtering to listing, counts, category totals, and trends.
- **Before → after:** Deleted expense could affect dashboard totals → it is absent from all operational views.
- **Verification:** Controlled `browser-create-fixture` (12.34) was soft-deleted; fresh browser reload, API totals, and MySQL inspection confirmed it was absent while its row remained with `is_deleted=1`. **PASS.**

## 5. Final-page total is wrong — High

- **Affected files:** `frontend/src/App.jsx`, `frontend/src/utils.js`
- **Original behaviour / reproduction:** With 11 active expenses, view page 2. The displayed total used an incorrect range/assumption rather than the records on that page.
- **Root cause:** Page-total logic was detached from the current paginated result set.
- **Implemented solution:** Calculate the total from the displayed page's expense rows using numeric values.
- **Before → after:** Incorrect partial-page total → exact current-page total with two-decimal formatting.
- **Verification:** Frontend regression test and browser page-2 total check. **PASS.**

## 6. Expense totals concatenate strings — Medium

- **Affected files:** `frontend/src/App.jsx`, `frontend/src/utils.js`
- **Original behaviour / reproduction:** Load numeric amounts supplied as JSON strings and inspect the page total. JavaScript `+` could concatenate strings.
- **Root cause:** Amounts were summed without coercing to numbers.
- **Implemented solution:** Convert safely to numbers before summing and format with two decimals.
- **Before → after:** Values such as `10` and `2` could display as `102` → `12.00`.
- **Verification:** Frontend regression test for numeric page-total calculation. **PASS.**

## 7. Amounts stored and calculated unsafely — High

- **Affected files:** `backend/models.py`, `backend/schema.sql`, `backend/app.py`, `backend/migrate_amount_to_decimal.py`
- **Original behaviour / reproduction:** Persist decimal expenses under the original text amount schema and aggregate them. Invalid/non-numeric strings and precision ambiguity were possible.
- **Root cause:** `expense.amount` was a string column and request/calculation paths did not enforce a fixed monetary representation.
- **Implemented solution:** Use `DECIMAL(12,2)` / SQLAlchemy `Numeric(12,2)`, Decimal-aware calculations, request validation, and a migration that refuses invalid existing rows.
- **Before → after:** Text financial data and unsafe aggregates → validated fixed-point monetary values.
- **Verification:** Schema/model consistency review, migration no-op verification once decimal was present, and backend amount-validation tests. **PASS.**

## 8. Invalid request values cause server errors — Medium

- **Affected files:** `backend/app.py`
- **Original behaviour / reproduction:** Request `/api/expenses?page=abc` or submit invalid query/body values. Parsing raised uncaught errors and could return an HTML 500 response.
- **Root cause:** Query/body conversion was not validated at the API boundary.
- **Implemented solution:** Validate JSON and query values; return structured 400 JSON errors for invalid input.
- **Before → after:** Internal error/HTML response → clear client error such as `{"error":"page must be an integer"}`.
- **Verification:** Direct API request and backend regression assertions. **PASS.**

## 9. Category deletion lacks safe conflict handling — High

- **Affected files:** `backend/app.py`
- **Original behaviour / reproduction:** Create a category with associated expenses, then send the category deletion request. The endpoint did not check the relationship before attempting deletion, leaving the outcome dependent on database constraint handling.
- **Root cause:** Deletion did not check for expense references before executing the delete.
- **Implemented solution:** Reject deletion with HTTP 409 when expenses reference the category, preserving financial history even if a referenced expense was soft-deleted.
- **Before → after:** Database-dependent failure/unsafe request → conflict response preserving financial history.
- **Verification:** Backend regression test for referenced and unreferenced category deletion. **PASS.**

## 10. New-expense date uses UTC, not local date — Medium

- **Affected files:** `frontend/src/App.jsx`, `frontend/src/utils.js`
- **Original behaviour / reproduction:** Near local midnight in a non-UTC timezone, submit a new expense without choosing a date. `toISOString()` could supply the prior/next calendar date.
- **Root cause:** The submission fallback derived its date from UTC rather than local date components.
- **Implemented solution:** Build the fallback `YYYY-MM-DD` from local date getters.
- **Before → after:** Possible wrong calendar date → the submission fallback uses the local calendar date.
- **Verification:** Controlled `Asia/Kolkata` frontend regression test. **PASS.** Browser clock emulation was unavailable for additional manual verification.

## 11. MySQL password breaks the connection URI — High

- **Affected files:** `backend/config.py`, `backend/.env.example`
- **Original behaviour / reproduction:** Set a database password containing URI-reserved characters, start Flask, and attempt database access. String interpolation could parse the password as URI syntax.
- **Root cause:** The SQLAlchemy connection string was manually constructed.
- **Implemented solution:** Build it with `sqlalchemy.engine.URL.create`, which safely encodes individual components.
- **Before → after:** Reserved characters could corrupt credentials/connection → URL components are encoded safely.
- **Verification:** Configuration review and successful local database/API test using the configured local environment. **PASS.** A reserved-character password fixture was not substituted into the user's real credentials.

## Test scope and limitations

- Final automated results: 5 backend `unittest` cases passed; frontend Node regression tests passed; `pip check` passed; Vite production build passed.
- Browser QA covered creation, persistence, deletion, empty/error states, reports, charts, pagination, and refresh behaviour.
- Expense editing remains outside the original application's implemented feature set, so there is no edit regression test.
- The controlled baseline invalid amount `abc` was handled explicitly for the assessment database. The migration tool otherwise stops on invalid financial records and requires a business decision.
