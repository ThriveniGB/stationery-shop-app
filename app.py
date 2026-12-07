import os
import hashlib
import secrets
from datetime import date
from functools import wraps

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret")


# ---------- 1. DATABASE HELPERS ----------
def connect():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME", "store_db"),
    )


def query(sql, params=()):
    conn = connect()
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def execute(sql, params=()):
    conn = connect()
    cur = conn.cursor()
    cur.execute(sql, params)
    conn.commit()
    cur.close()
    conn.close()


# ---------- 2. PASSWORD HASHING ----------
def make_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), 100000
    ).hex()
    return f"{salt}${digest}"


def check_hash(password, stored):
    salt = stored.split("$")[0]
    return secrets.compare_digest(make_hash(password, salt), stored)


def create_default_admin():
    """Only if the admin table is empty: creates admin / admin123."""
    if not query("SELECT 1 FROM admin LIMIT 1"):
        execute(
            "INSERT INTO admin (username, password_hash, full_name, role) "
            "VALUES (%s, %s, %s, %s)",
            ("admin", make_hash("admin123"), "Shop Admin", "Admin"),
        )


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return jsonify(error="Please log in first"), 401
        return view(*args, **kwargs)
    return wrapper


# ---------- 3. SHOW THE PAGE ----------
@app.route("/")
def home():
    return render_template("index.html")


# ---------- 4. LOGIN ----------
@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json()
    rows = query(
        "SELECT password_hash, full_name, role FROM admin WHERE username = %s",
        (data.get("username", "").strip(),),
    )
    if rows and check_hash(data.get("password", ""), rows[0]["password_hash"]):
        session["user"] = rows[0]["full_name"]
        return jsonify(name=rows[0]["full_name"], role=rows[0]["role"])
    return jsonify(error="Wrong username or password"), 401


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify(ok=True)


@app.route("/api/me")
def me():
    return jsonify(name=session.get("user"))


# ---------- 5. PRODUCTS ----------
@app.route("/api/products")
@login_required
def products():
    return jsonify(query(
        "SELECT p.product_id, p.product_name, c.category_name, "
        "p.selling_price, p.stock_quantity, p.reorder_level "
        "FROM product p JOIN category c ON p.category_id = c.category_id "
        "ORDER BY p.product_id"
    ))


@app.route("/api/categories")
@login_required
def categories():
    return jsonify(query("SELECT category_id, category_name FROM category"))


@app.route("/api/products", methods=["POST"])
@login_required
def add_product():
    d = request.get_json()
    try:
        execute(
            "INSERT INTO product (product_name, category_id, cost_price, "
            "selling_price, stock_quantity, reorder_level) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (d["name"].strip(), int(d["category_id"]), float(d["cost"]),
             float(d["price"]), int(d["stock"]), int(d["reorder"])),
        )
    except (mysql.connector.Error, ValueError, KeyError) as e:
        return jsonify(error=str(e)), 400
    return jsonify(ok=True)


# ---------- 6. CUSTOMERS AND EMPLOYEES ----------
@app.route("/api/customers")
@login_required
def customers():
    return jsonify(query("SELECT customer_id, name, phone, email FROM customer"))


@app.route("/api/customers", methods=["POST"])
@login_required
def add_customer():
    d = request.get_json()
    try:
        execute(
            "INSERT INTO customer (name, phone, email, address) VALUES (%s, %s, %s, %s)",
            (d["name"].strip(), d["phone"].strip(),
             d.get("email", "").strip() or None, d.get("address", "").strip() or None),
        )
    except (mysql.connector.Error, KeyError) as e:
        return jsonify(error=str(e)), 400
    return jsonify(ok=True)


@app.route("/api/employees")
@login_required
def employees():
    return jsonify(query("SELECT employee_id, name FROM employee"))


# ---------- 7. NEW SALE (one safe transaction) ----------
@app.route("/api/sales", methods=["POST"])
@login_required
def new_sale():
    d = request.get_json()
    items = d.get("items", [])
    mode = {"cash": "Cash", "upi": "UPI", "card": "Card"}.get(
        str(d.get("payment_mode", "")).lower()
    )
    if not items:
        return jsonify(error="Add at least one product"), 400
    if not mode:
        return jsonify(error="Choose a payment mode"), 400

    conn = connect()
    cur = conn.cursor()
    try:
        cur.execute("SELECT 1 FROM employee WHERE employee_id = %s", (d["employee_id"],))
        if not cur.fetchone():
            return jsonify(error="Employee not found"), 400

        phone = (d.get("phone") or "").strip() or "0000000000"
        cur.execute("SELECT customer_id, name FROM customer WHERE phone = %s", (phone,))
        cust = cur.fetchone()
        if not cust:
            return jsonify(error="Customer not found. Add them in the Customers tab first"), 400

        cart, total = {}, 0
        for it in items:
            pid, qty = int(it["product_id"]), int(it["quantity"])
            if qty <= 0:
                return jsonify(error="Quantity must be above 0"), 400
            cur.execute(
                "SELECT product_name, selling_price, stock_quantity "
                "FROM product WHERE product_id = %s FOR UPDATE", (pid,))
            row = cur.fetchone()
            if not row:
                return jsonify(error=f"Product {pid} not found"), 400
            name, price, stock = row
            already = cart[pid][2] if pid in cart else 0
            if already + qty > stock:
                return jsonify(error=f"Only {stock} {name} in stock"), 400
            cart[pid] = [name, price, already + qty]

        total = sum(price * qty for _, price, qty in cart.values())
        today = date.today()
        cur.execute(
            "INSERT INTO sale (customer_id, employee_id, sale_date, total_amount) "
            "VALUES (%s, %s, %s, %s)", (cust[0], d["employee_id"], today, total))
        sale_id = cur.lastrowid
        for pid, (name, price, qty) in cart.items():
            cur.execute(
                "INSERT INTO sale_details (sale_id, product_id, quantity, unit_price) "
                "VALUES (%s, %s, %s, %s)", (sale_id, pid, qty, price))
            cur.execute(
                "UPDATE product SET stock_quantity = stock_quantity - %s "
                "WHERE product_id = %s", (qty, pid))
        cur.execute(
            "INSERT INTO payment (sale_id, payment_date, amount, payment_mode) "
            "VALUES (%s, %s, %s, %s)", (sale_id, today, total, mode))
        conn.commit()
        lines = [{"name": n, "price": float(p), "qty": q} for n, p, q in cart.values()]
        return jsonify(sale_id=sale_id, date=str(today), customer=cust[1],
                       lines=lines, total=float(total), mode=mode)
    except (mysql.connector.Error, ValueError, KeyError, TypeError) as e:
        conn.rollback()
        return jsonify(error=f"Nothing saved: {e}"), 400
    finally:
        cur.close()
        conn.close()


# ---------- 8. REPORTS ----------
@app.route("/api/low-stock")
@login_required
def low_stock():
    return jsonify(query(
        "SELECT product_name, stock_quantity, reorder_level FROM product "
        "WHERE stock_quantity <= reorder_level"))


@app.route("/api/today")
@login_required
def today_sales():
    row = query(
        "SELECT COUNT(*) AS bills, COALESCE(SUM(total_amount), 0) AS total "
        "FROM sale WHERE sale_date = %s", (date.today(),))[0]
    return jsonify(row)


# ---------- 9. START THE WEBSITE ----------
if __name__ == "__main__":
    create_default_admin()
    app.run(debug=True)