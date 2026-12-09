# Wiremit Transfers Service

This is the first version of the Wiremit USD transfers service, built with Python, Flask, and MySQL, along with a simple HTML and JavaScript page to create and view transfers.

## Where I focused and why

I spent most of my time on the backend API and the database layer because getting money calculations and validation right matters most in a payments service.

1. Fee calculation in `app/fees.py` uses Python `Decimal` instead of `float` so percentages round cleanly to two decimal places without binary rounding issues.
2. Queries in `app/routes.py` use parameterized SQL with `PyMySQL` rather than an ORM, which keeps the queries straightforward and easy to read.
3. Input validation happens in Flask before any insert, and MySQL enforces `ENUM`, `CHECK`, and foreign-key constraints in `schema.sql` as a backup.

## Assumptions

1. I used MySQL (`PyMySQL`) instead of PostgreSQL so it works directly with a local MySQL setup as well as Docker.
2. In `queries.sql`, the monthly volume query counts `PENDING` and `PAID` transfers and leaves out `CANCELLED` and `FAILED` transfers.
3. I added helper endpoints (`GET /customers`, `POST /customers`, `GET /customers/<id>/recipients`, and `POST /customers/<id>/recipients`) alongside the five required endpoints so the web form can load and save fictional test customers and recipients dynamically.

## Running locally with MySQL

1. Start your local MySQL server (for example, start MySQL in the XAMPP Control Panel).
2. Load the schema and sample data:

```bash
mysql -u root -p < schema.sql
```

3. Copy `.env.example` to `.env` and update `DB_USER` and `DB_PASSWORD` to match your local MySQL login (for a default XAMPP setup, `DB_USER` is `root` and `DB_PASSWORD` is blank).
4. Install the Python dependencies and start the app:

```bash
pip install -r requirements.txt
python run.py
```

5. Open `http://127.0.0.1:5000` in your browser.

## Running with Docker Compose

If you have Docker installed, you can start both MySQL (with `schema.sql` loaded automatically) and the Flask API with one command:

```bash
docker compose up --build
```

The API and web page will be available at `http://localhost:5000`.

## Running the tests

Run the unit and API tests with:

```bash
pytest -v
```

`tests/test_fees.py` verifies the fee calculation cases and amount limits. `tests/test_api.py` tests the API routes, including invalid inputs, cancellation conflicts, and status filtering, using an in-memory SQLite adapter so the test suite can run without a live MySQL server.

## Running the reporting queries

With local MySQL:

```bash
mysql -u root -p < queries.sql
```

With Docker Compose (replace `root_dev_pass` if you set `DOCKER_ROOT_PASSWORD` in `.env`):

```bash
docker compose exec -T db mysql -u root -proot_dev_pass < queries.sql
```

## API endpoints

* `GET /health` checks the database connection and returns `200` if reachable or `503` if not.
* `POST /transfers` validates `customerId`, `recipientId`, and `amount` (between 10 and 1,000), calculates the fee and total, saves the transfer as `PENDING`, and returns `201`.
* `GET /transfers/<id>` returns one transfer, or `404` if it does not exist.
* `PATCH /transfers/<id>/cancel` cancels a `PENDING` transfer, or returns `409` if it has another status.
* `GET /customers/<id>/transfers` returns a customer's transfers newest first and accepts an optional `?status=` filter.

## What I would do next

1. Add idempotency keys to `POST /transfers` so retried requests cannot create duplicate transfers.
2. Add authentication so customers can only view and send transfers for their own accounts.
3. Move from a single `schema.sql` file to versioned database migrations.
4. Add pagination on `GET /customers/<id>/transfers` once a customer has many transfers.
5. Add an integration test job in CI that runs against a real MySQL container.
