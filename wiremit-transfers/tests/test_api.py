import sqlite3
import pytest
from pymysql import MySQLError

from app import create_app, db


class _DictCursorWrapper:
    def __init__(self, sqlite_conn):
        self._conn = sqlite_conn
        self._cursor = sqlite_conn.cursor()
        self.lastrowid = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._cursor.close()

    def execute(self, query, params=None):
        sqlite_query = query.replace("%s", "?")
        self._cursor.execute(sqlite_query, params or ())
        self.lastrowid = self._cursor.lastrowid

    def fetchone(self):
        row = self._cursor.fetchone()
        return dict(row) if row is not None else None

    def fetchall(self):
        return [dict(row) for row in self._cursor.fetchall()]


class _ConnectionWrapper:
    def __init__(self, sqlite_conn):
        self._conn = sqlite_conn

    def cursor(self):
        return _DictCursorWrapper(self._conn)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        # Keep the shared in-memory DB open for the duration of the test
        pass


def _build_test_db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            phone TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE recipients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            country TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE transfers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            recipient_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            fee REAL NOT NULL,
            total REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'PENDING',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        INSERT INTO customers (full_name, email, phone) VALUES
            ('Tinashe Moyo', 'tinashe@example.com', '+263770001001'),
            ('Rutendo Chikwanda', 'rutendo@example.com', '+263770001002');

        INSERT INTO recipients (customer_id, full_name, phone, country) VALUES
            (1, 'Tendai Moyo', '+27820001101', 'South Africa'),
            (2, 'Kudzai Sibanda', '+27820002202', 'South Africa');

        INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
            (1, 1, 100.00, 3.00, 103.00, 'PAID', '2026-12-01 09:00:00'),
            (1, 1, 50.00, 2.00, 52.00, 'PENDING', '2026-12-02 10:00:00');
        """
    )
    return conn


@pytest.fixture
def client(monkeypatch):
    sqlite_conn = _build_test_db()
    monkeypatch.setattr(db, "get_connection", lambda: _ConnectionWrapper(sqlite_conn))
    app = create_app({"TESTING": True})
    with app.test_client() as test_client:
        yield test_client
    sqlite_conn.close()


def test_health_ok(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


def test_health_db_error(monkeypatch):
    def broken_connection():
        raise MySQLError("connection refused")

    monkeypatch.setattr(db, "get_connection", broken_connection)
    app = create_app({"TESTING": True})
    with app.test_client() as test_client:
        res = test_client.get("/health")
        assert res.status_code == 503
        assert res.get_json()["status"] == "error"


def test_create_transfer_success(client):
    res = client.post(
        "/transfers",
        json={"customerId": 1, "recipientId": 1, "amount": 50},
    )
    assert res.status_code == 201
    data = res.get_json()
    assert data["amount"] == 50.0
    assert data["fee"] == 2.0
    assert data["total"] == 52.0
    assert data["status"] == "PENDING"
    assert data["customerId"] == 1
    assert data["recipientId"] == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"customerId": 1, "recipientId": 1, "amount": 9.99},
        {"customerId": 1, "recipientId": 1, "amount": 1000.01},
        {"customerId": 1, "recipientId": 1, "amount": "not-a-number"},
        {"customerId": 999, "recipientId": 1, "amount": 50},
        # Recipient 2 belongs to customer 2, not customer 1
        {"customerId": 1, "recipientId": 2, "amount": 50},
        {"customerId": 1},
    ],
)
def test_create_transfer_invalid_input(client, payload):
    res = client.post("/transfers", json=payload)
    assert res.status_code == 400
    assert "error" in res.get_json()


def test_get_transfer_and_not_found(client):
    res = client.get("/transfers/1")
    assert res.status_code == 200
    assert res.get_json()["id"] == 1

    missing = client.get("/transfers/9999")
    assert missing.status_code == 404


def test_cancel_transfer_rules(client):
    # Transfer 2 is PENDING -> should cancel cleanly
    res = client.patch("/transfers/2/cancel")
    assert res.status_code == 200
    assert res.get_json()["status"] == "CANCELLED"

    # Transfer 1 is PAID -> should return 409 Conflict
    conflict = client.patch("/transfers/1/cancel")
    assert conflict.status_code == 409

    missing = client.patch("/transfers/9999/cancel")
    assert missing.status_code == 404


def test_list_customer_transfers_order_and_filter(client):
    res = client.get("/customers/1/transfers")
    assert res.status_code == 200
    items = res.get_json()["transfers"]
    assert len(items) == 2
    # Newest first: transfer 2 (Dec 2) before transfer 1 (Dec 1)
    assert [t["id"] for t in items] == [2, 1]

    filtered = client.get("/customers/1/transfers?status=PAID")
    assert filtered.status_code == 200
    assert [t["id"] for t in filtered.get_json()["transfers"]] == [1]

    bad_status = client.get("/customers/1/transfers?status=UNKNOWN")
    assert bad_status.status_code == 400


def test_create_customer_and_recipient(client):
    res = client.post(
        "/customers",
        json={
            "fullName": "Nyasha Banda",
            "email": "nyasha@example.com",
            "phone": "+263770001099",
        },
    )
    assert res.status_code == 201
    cust_id = res.get_json()["id"]

    dup = client.post(
        "/customers",
        json={
            "fullName": "Nyasha Banda",
            "email": "nyasha@example.com",
            "phone": "+263770001099",
        },
    )
    assert dup.status_code == 409

    rec = client.post(
        f"/customers/{cust_id}/recipients",
        json={
            "fullName": "Tariro Mupfumi",
            "phone": "+27820009900",
            "country": "South Africa",
        },
    )
    assert rec.status_code == 201
    assert rec.get_json()["customerId"] == cust_id

