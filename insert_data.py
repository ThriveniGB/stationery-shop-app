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

    # Safety: do nothing if data was already added
    cursor.execute("SELECT COUNT(*) FROM category")
    if cursor.fetchone()[0] > 0:
        print("Data already exists. Nothing inserted.")
    else:
        cursor.executemany(
            "INSERT INTO category (category_name, description) VALUES (%s, %s)",
            [
                ("Writing", "Pens and pencils"),
                ("Paper", "Notebooks and sheets"),
                ("Office", "Office supplies"),
                ("Art", "Colours and drawing items"),
            ],
        )

        cursor.executemany(
            "INSERT INTO supplier (supplier_name, phone, email, address) "
            "VALUES (%s, %s, %s, %s)",
            [
                ("Sri Paper Traders", "9000000001", "sripaper@example.com", "Main Road"),
                ("Classic Stationers", "9000000002", "classic@example.com", "Market Street"),
            ],
        )

        cursor.executemany(
            "INSERT INTO employee (name, phone, email, designation, salary, hire_date) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            [
                ("Anita", "9100000001", "anita@example.com", "Cashier", 15000, "2025-01-10"),
                ("Suresh", "9100000002", "suresh@example.com", "Manager", 25000, "2024-06-01"),
            ],
        )

        cursor.executemany(
            "INSERT INTO customer (name, phone, email, address) VALUES (%s, %s, %s, %s)",
            [
                ("Ravi", "9876543210", "ravi@example.com", "Gandhi Nagar"),
                ("Meena", "9876500001", "meena@example.com", "Lake View"),
                ("Walk-in", "0000000000", None, None),
            ],
        )

        cursor.executemany(
            "INSERT INTO product (product_name, category_id, cost_price, "
            "selling_price, stock_quantity, reorder_level) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            [
                ("Pen", 1, 6, 10, 100, 20),
                ("Pencil", 1, 3, 5, 150, 30),
                ("Notebook", 2, 18, 25, 80, 15),
                ("A4 Paper Pack", 2, 180, 220, 25, 5),
                ("Stapler", 3, 60, 85, 20, 5),
                ("Colour Box", 4, 40, 60, 30, 10),
            ],
        )

        connection.commit()
        print("SUCCESS: sample data inserted")

    for table in ["category", "supplier", "employee", "customer", "product"]:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        print(table, "->", cursor.fetchone()[0], "rows")

    cursor.close()
    connection.close()
except mysql.connector.Error as error:
    print("FAILED:", error)