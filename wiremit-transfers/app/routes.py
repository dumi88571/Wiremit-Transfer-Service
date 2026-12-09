from flask import Blueprint, jsonify, render_template, request
from pymysql import MySQLError

from app import db
from app.fees import calculate_fee, parse_amount

bp = Blueprint("transfers", __name__)

VALID_STATUSES = {"PENDING", "PAID", "FAILED", "CANCELLED"}

TRANSFER_SELECT = """
    SELECT
        t.id,
        t.customer_id,
        t.recipient_id,
        c.full_name AS customer_name,
        r.full_name AS recipient_name,
        t.amount,
        t.fee,
        t.total,
        t.status,
        t.created_at
    FROM transfers t
    JOIN customers c ON c.id = t.customer_id
    JOIN recipients r ON r.id = t.recipient_id
"""


def _serialize_transfer(row):
    created_at = row["created_at"]
    if hasattr(created_at, "isoformat"):
        created_at = created_at.isoformat()

    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        "customerName": row.get("customer_name"),
        "recipientName": row.get("recipient_name"),
        "amount": float(row["amount"]),
        "fee": float(row["fee"]),
        "total": float(row["total"]),
        "status": row["status"],
        "createdAt": created_at,
    }


def _clean_text(payload, key):
    val = payload.get(key)
    if not isinstance(val, str):
        return ""
    return val.strip()


def _parse_positive_int(value, field_name):
    if isinstance(value, (bool, float)) or value is None:
        raise ValueError(f"{field_name} must be a positive integer.")
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be a positive integer.")

    if parsed <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")
    return parsed


def _fetch_transfer_by_id(cursor, transfer_id):
    cursor.execute(TRANSFER_SELECT + " WHERE t.id = %s", (transfer_id,))
    return cursor.fetchone()


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/health")
def health():
    conn = None
    try:
        conn = db.get_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return jsonify({"status": "ok"}), 200
    except MySQLError:
        return jsonify({"status": "error", "message": "Database unreachable"}), 503
    except Exception:
        return jsonify({"status": "error", "message": "Database unreachable"}), 503
    finally:
        if conn is not None:
            conn.close()


@bp.get("/customers")
def list_customers():
    conn = db.get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, full_name, email, phone FROM customers ORDER BY id ASC"
            )
            rows = cursor.fetchall()
        customers = [
            {
                "id": r["id"],
                "fullName": r["full_name"],
                "email": r["email"],
                "phone": r["phone"],
            }
            for r in rows
        ]
        return jsonify({"customers": customers}), 200
    finally:
        conn.close()


@bp.post("/customers")
def create_customer():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    full_name = _clean_text(payload, "fullName")
    email = _clean_text(payload, "email").lower()
    phone = _clean_text(payload, "phone")

    if not full_name or not email or not phone:
        return jsonify({"error": "fullName, email, and phone are required."}), 400
    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({"error": "Please enter a valid email address."}), 400

    conn = db.get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM customers WHERE email = %s", (email,))
            if cursor.fetchone():
                return jsonify({"error": "A customer with that email already exists."}), 409

            cursor.execute(
                "INSERT INTO customers (full_name, email, phone) VALUES (%s, %s, %s)",
                (full_name, email, phone),
            )
            customer_id = cursor.lastrowid
            conn.commit()
        return (
            jsonify(
                {
                    "id": customer_id,
                    "fullName": full_name,
                    "email": email,
                    "phone": phone,
                }
            ),
            201,
        )
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@bp.get("/customers/<int:customer_id>/recipients")
def list_customer_recipients(customer_id):
    conn = db.get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM customers WHERE id = %s", (customer_id,))
            if not cursor.fetchone():
                return jsonify({"error": "Customer not found."}), 404

            cursor.execute(
                """
                SELECT id, full_name, phone, country
                FROM recipients
                WHERE customer_id = %s
                ORDER BY id ASC
                """,
                (customer_id,),
            )
            rows = cursor.fetchall()
        recipients = [
            {
                "id": r["id"],
                "fullName": r["full_name"],
                "phone": r["phone"],
                "country": r["country"],
            }
            for r in rows
        ]
        return jsonify({"customerId": customer_id, "recipients": recipients}), 200
    finally:
        conn.close()


@bp.post("/customers/<int:customer_id>/recipients")
def create_recipient(customer_id):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    full_name = _clean_text(payload, "fullName")
    phone = _clean_text(payload, "phone")
    country = _clean_text(payload, "country")

    if not full_name or not phone or not country:
        return jsonify({"error": "fullName, phone, and country are required."}), 400

    conn = db.get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM customers WHERE id = %s", (customer_id,))
            if not cursor.fetchone():
                return jsonify({"error": "Customer not found."}), 404

            cursor.execute(
                """
                INSERT INTO recipients (customer_id, full_name, phone, country)
                VALUES (%s, %s, %s, %s)
                """,
                (customer_id, full_name, phone, country),
            )
            recipient_id = cursor.lastrowid
            conn.commit()
        return (
            jsonify(
                {
                    "id": recipient_id,
                    "customerId": customer_id,
                    "fullName": full_name,
                    "phone": phone,
                    "country": country,
                }
            ),
            201,
        )
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@bp.post("/transfers")
def create_transfer():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    try:
        customer_id = _parse_positive_int(payload.get("customerId"), "customerId")
        recipient_id = _parse_positive_int(payload.get("recipientId"), "recipientId")
        amount = parse_amount(payload.get("amount"))
    except ValueError as err:
        return jsonify({"error": str(err)}), 400

    fee = calculate_fee(amount)
    total = amount + fee

    conn = db.get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM customers WHERE id = %s", (customer_id,))
            if not cursor.fetchone():
                return jsonify({"error": "Customer not found."}), 400

            cursor.execute(
                "SELECT id, customer_id FROM recipients WHERE id = %s",
                (recipient_id,),
            )
            recipient = cursor.fetchone()
            if not recipient or recipient["customer_id"] != customer_id:
                return jsonify(
                    {"error": "Recipient does not belong to this customer."}
                ), 400

            cursor.execute(
                """
                INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
                VALUES (%s, %s, %s, %s, %s, 'PENDING')
                """,
                (customer_id, recipient_id, str(amount), str(fee), str(total)),
            )
            transfer_id = cursor.lastrowid
            conn.commit()

            created = _fetch_transfer_by_id(cursor, transfer_id)
        return jsonify(_serialize_transfer(created)), 201
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@bp.get("/transfers/<int:transfer_id>")
def get_transfer(transfer_id):
    conn = db.get_connection()
    try:
        with conn.cursor() as cursor:
            row = _fetch_transfer_by_id(cursor, transfer_id)
        if not row:
            return jsonify({"error": "Transfer not found."}), 404
        return jsonify(_serialize_transfer(row)), 200
    finally:
        conn.close()


@bp.patch("/transfers/<int:transfer_id>/cancel")
def cancel_transfer(transfer_id):
    conn = db.get_connection()
    try:
        with conn.cursor() as cursor:
            row = _fetch_transfer_by_id(cursor, transfer_id)
            if not row:
                return jsonify({"error": "Transfer not found."}), 404

            if row["status"] != "PENDING":
                return (
                    jsonify(
                        {
                            "error": f"Only PENDING transfers can be cancelled (current status: {row['status']})."
                        }
                    ),
                    409,
                )

            cursor.execute(
                "UPDATE transfers SET status = 'CANCELLED' WHERE id = %s",
                (transfer_id,),
            )
            conn.commit()
            updated = _fetch_transfer_by_id(cursor, transfer_id)
        return jsonify(_serialize_transfer(updated)), 200
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@bp.get("/customers/<int:customer_id>/transfers")
def list_customer_transfers(customer_id):
    status_filter = request.args.get("status")
    if status_filter is not None and status_filter.strip() != "":
        status_filter = status_filter.strip().upper()
        if status_filter not in VALID_STATUSES:
            return (
                jsonify(
                    {
                        "error": "Invalid status filter. Allowed: PENDING, PAID, FAILED, CANCELLED."
                    }
                ),
                400,
            )
    else:
        status_filter = None

    conn = db.get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM customers WHERE id = %s", (customer_id,))
            if not cursor.fetchone():
                return jsonify({"error": "Customer not found."}), 404

            sql = TRANSFER_SELECT + " WHERE t.customer_id = %s"
            params = [customer_id]

            if status_filter:
                sql += " AND t.status = %s"
                params.append(status_filter)

            sql += " ORDER BY t.created_at DESC, t.id DESC"
            cursor.execute(sql, tuple(params))
            rows = cursor.fetchall()

        return (
            jsonify(
                {
                    "customerId": customer_id,
                    "transfers": [_serialize_transfer(row) for row in rows],
                }
            ),
            200,
        )
    finally:
        conn.close()
