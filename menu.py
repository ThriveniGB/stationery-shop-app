import os
import hashlib
import secrets
import getpass
from datetime import date
import mysql.connector
from dotenv import load_dotenv

load_dotenv()


def connect():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database="store_db",
    )


def make_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), 100000
    ).hex()
    return f"{salt}${digest}"


def check_hash(password, stored):
    salt = stored.split("$")[0]
    return secrets.compare_digest(make_hash(password, salt), stored)


def show(sql, params=()):
    conn = connect()
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def login():
    username = input("Username: ").strip()
    password = getpass.getpass("Password: ")
    rows = show(
        "SELECT password_hash, full_name, role FROM admin WHERE username = %s",
        (username,),
    )
    if rows and check_hash(password, rows[0][0]):
        print(f"\nLOGIN OK. Welcome {rows[0][1]} ({rows[0][2]})")
        return True
    print("LOGIN FAILED: wrong username or password")
    return False


def view_products():
    print("\nID | Name | Category | Price | Stock")
    for r in show(
        "SELECT p.product_id, p.product_name, c.category_name, "
        "p.selling_price, p.stock_quantity "
        "FROM product p JOIN category c ON p.category_id = c.category_id "
        "ORDER BY p.product_id"
    ):
        print(r)


def add_product():
    print("\nCategories:")
    for r in show("SELECT category_id, category_name FROM category"):
        print(r)
    name = input("Product name: ").strip()
    cat = int(input("Category ID: "))
    cost = float(input("Cost price: "))
    price = float(input("Selling price: "))
    stock = int(input("Opening stock: "))
    reorder = int(input("Reorder level: "))
    conn = connect()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO product (product_name, category_id, cost_price, "
        "selling_price, stock_quantity, reorder_level) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (name, cat, cost, price, stock, reorder),
    )
    conn.commit()
    cur.close()
    conn.close()
    print("SUCCESS: product added")


def add_customer():
    name = input("Customer name: ").strip()
    phone = input("Phone: ").strip()
    email = input("Email (optional): ").strip() or None
    address = input("Address (optional): ").strip() or None
    conn = connect()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO customer (name, phone, email, address) VALUES (%s, %s, %s, %s)",
        (name, phone, email, address),
    )
    conn.commit()
    cur.close()
    conn.close()
    print("SUCCESS: customer added")


def new_sale():
    conn = connect()
    cur = conn.cursor()
    try:
        print("\nEmployees:")
        cur.execute("SELECT employee_id, name FROM employee")
        for r in cur.fetchall():
            print(r)
        emp_id = int(input("Employee ID: "))
        cur.execute("SELECT 1 FROM employee WHERE employee_id = %s", (emp_id,))
        if not cur.fetchone():
            print("Employee not found.")
            return

        phone = input("Customer phone (blank = walk-in): ").strip() or "0000000000"
        cur.execute("SELECT customer_id, name FROM customer WHERE phone = %s", (phone,))
        cust = cur.fetchone()
        if not cust:
            print("Customer not found. Add them from the menu first.")
            return
        print("Customer:", cust[1])

        cart = {}  # product_id -> [name, price, qty]
        while True:
            pid_text = input("Product ID (blank = finish): ").strip()
            if not pid_text:
                break
            pid = int(pid_text)
            qty = int(input("Quantity: "))
            if qty <= 0:
                print("Quantity must be above 0.")
                continue
            cur.execute(
                "SELECT product_name, selling_price, stock_quantity "
                "FROM product WHERE product_id = %s FOR UPDATE",
                (pid,),
            )
            row = cur.fetchone()
            if not row:
                print("Product not found.")
                continue
            name, price, stock = row
            already = cart[pid][2] if pid in cart else 0
            if already + qty > stock:
                print(f"Only {stock} {name} in stock.")
                continue
            cart[pid] = [name, price, already + qty]
            print(f"Added {qty} x {name}")

        if not cart:
            print("Empty bill. Cancelled.")
            return

        modes = {"cash": "Cash", "upi": "UPI", "card": "Card"}
        mode = modes.get(input("Payment mode (Cash/UPI/Card): ").strip().lower())
        if not mode:
            print("Invalid payment mode. Cancelled.")
            return

        total = sum(price * qty for _, price, qty in cart.values())
        today = date.today()

        cur.execute(
            "INSERT INTO sale (customer_id, employee_id, sale_date, total_amount) "
            "VALUES (%s, %s, %s, %s)",
            (cust[0], emp_id, today, total),
        )
        sale_id = cur.lastrowid

        for pid, (name, price, qty) in cart.items():
            cur.execute(
                "INSERT INTO sale_details (sale_id, product_id, quantity, unit_price) "
                "VALUES (%s, %s, %s, %s)",
                (sale_id, pid, qty, price),
            )
            cur.execute(
                "UPDATE product SET stock_quantity = stock_quantity - %s "
                "WHERE product_id = %s",
                (qty, pid),
            )

        cur.execute(
            "INSERT INTO payment (sale_id, payment_date, amount, payment_mode) "
            "VALUES (%s, %s, %s, %s)",
            (sale_id, today, total, mode),
        )
        conn.commit()

        print(f"\n===== BILL #{sale_id} | {today} =====")
        print("Customer:", cust[1])
        for name, price, qty in cart.values():
            print(f"{name:<18} {qty} x {price} = {price * qty}")
        print(f"TOTAL: {total}  ({mode})")
    except (mysql.connector.Error, ValueError) as error:
        conn.rollback()
        print("FAILED, nothing saved:", error)
    finally:
        cur.close()
        conn.close()


def low_stock():
    print("\nLOW STOCK (name, stock, reorder level)")
    rows = show(
        "SELECT product_name, stock_quantity, reorder_level FROM product "
        "WHERE stock_quantity <= reorder_level"
    )
    if not rows:
        print("All products are well stocked.")
    for r in rows:
        print(r)


def todays_sales():
    count, total = show(
        "SELECT COUNT(*), COALESCE(SUM(total_amount), 0) FROM sale "
        "WHERE sale_date = %s",
        (date.today(),),
    )[0]
    print(f"\nToday: {count} bills, total {total}")


ACTIONS = {
    "1": view_products,
    "2": add_product,
    "3": add_customer,
    "4": new_sale,
    "5": low_stock,
    "6": todays_sales,
}

try:
    if login():
        while True:
            print(
                "\n===== STATIONERY SHOP =====\n"
                "1) View products and stock\n"
                "2) Add product\n"
                "3) Add customer\n"
                "4) New sale (bill)\n"
                "5) Low stock report\n"
                "6) Today's sales\n"
                "7) Exit"
            )
            choice = input("Choose: ").strip()
            if choice == "7":
                print("Goodbye!")
                break
            action = ACTIONS.get(choice)
            if not action:
                print("Please type a number from 1 to 7")
                continue
            try:
                action()
            except (mysql.connector.Error, ValueError) as error:
                print("FAILED:", error)
except mysql.connector.Error as error:
    print("FAILED:", error)