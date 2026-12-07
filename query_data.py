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

    print("\n1) All products")
    cursor.execute("SELECT product_id, product_name, selling_price FROM product")
    for row in cursor.fetchall():
        print(row)

    print("\n2) Products with their category (JOIN)")
    cursor.execute(
        "SELECT p.product_name, c.category_name, p.selling_price "
        "FROM product p JOIN category c ON p.category_id = c.category_id"
    )
    for row in cursor.fetchall():
        print(row)

    print("\n3) Products priced above 50")
    cursor.execute(
        "SELECT product_name, selling_price FROM product "
        "WHERE selling_price > 50 ORDER BY selling_price DESC"
    )
    for row in cursor.fetchall():
        print(row)

    print("\n4) Products per category (GROUP BY)")
    cursor.execute(
        "SELECT c.category_name, COUNT(*) FROM product p "
        "JOIN category c ON p.category_id = c.category_id "
        "GROUP BY c.category_name"
    )
    for row in cursor.fetchall():
        print(row)

    cursor.close()
    connection.close()
except mysql.connector.Error as error:
    print("FAILED:", error)