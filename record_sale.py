import os
from datetime import date
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

CUSTOMER_ID = 1   # Ravi
EMPLOYEE_ID = 1   # Anita
ITEMS = [(3, 3), (1, 2)]   # (product_id, quantity): 3 Notebook, 2 Pen
PAYMENT_MODE = "UPI"

connection = None
try:
    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database="store_db",
    )
    cursor = connection.cursor()

    # 1) Check stock and work out the total
    total = 0
    lines = []
    for product_id, qty in ITEMS:
        cursor.execute(
            "SELECT product_name, selling_price, stock_quantity "
            "FROM product WHERE product_id = %s FOR UPDATE",
            (product_id,),
        )
        name, price, stock = cursor.fetchone()
        if stock < qty:
            raise ValueError(f"Not enough stock for {name}")
        lines.append((product_id, qty, price))
        total += price * qty

    # 2) Save the bill
    cursor.execute(
        "INSERT INTO sale (customer_id, employee_id, sale_date, total_amount) "
        "VALUES (%s, %s, %s, %s)",
        (CUSTOMER_ID, EMPLOYEE_ID, date.today(), total),
    )
    sale_id = cursor.lastrowid

    # 3) Save the items and reduce the stock
    for product_id, qty, price in lines:
        cursor.execute(
            "INSERT INTO sale_details (sale_id, product_id, quantity, unit_price) "
            "VALUES (%s, %s, %s, %s)",
            (sale_id, product_id, qty, price),
        )
        cursor.execute(
            "UPDATE product SET stock_quantity = stock_quantity - %s "
            "WHERE product_id = %s",
            (qty, product_id),
        )

    # 4) Save the payment
    cursor.execute(
        "INSERT INTO payment (sale_id, payment_date, amount, payment_mode) "
        "VALUES (%s, %s, %s, %s)",
        (sale_id, date.today(), total, PAYMENT_MODE),
    )

    # Save everything together, or nothing
    connection.commit()
    print("SUCCESS: sale saved. Sale ID:", sale_id, "| Total:", total)

    # Show the bill
    cursor.execute(
        "SELECT p.product_name, sd.quantity, sd.unit_price "
        "FROM sale_details sd JOIN product p ON sd.product_id = p.product_id "
        "WHERE sd.sale_id = %s",
        (sale_id,),
    )
    print("\nBill items:")
    for row in cursor.fetchall():
        print(row)

    cursor.close()
    connection.close()

except (mysql.connector.Error, ValueError) as error:
    if connection:
        connection.rollback()
    print("FAILED:", error)