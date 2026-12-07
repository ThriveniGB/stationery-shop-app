import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

try:
    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database="store_db",
    )
    cursor = connection.cursor()

    print("1) Stock now (Notebook and Pen)")
    cursor.execute(
        "SELECT product_name, stock_quantity FROM product "
        "WHERE product_name IN ('Notebook', 'Pen')"
    )
    for row in cursor.fetchall():
        print(row)

    print("\n2) Full bill with customer, cashier and payment")
    cursor.execute(
        "SELECT s.sale_id, c.name, e.name, s.total_amount, "
        "pay.amount, pay.payment_mode "
        "FROM sale s "
        "JOIN customer c ON s.customer_id = c.customer_id "
        "JOIN employee e ON s.employee_id = e.employee_id "
        "JOIN payment pay ON pay.sale_id = s.sale_id"
    )
    for row in cursor.fetchall():
        print(row)

    cursor.close()
    connection.close()
except mysql.connector.Error as error:
    print("FAILED:", error)