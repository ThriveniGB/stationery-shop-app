import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

try:
    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )
    if connection.is_connected():
        print("SUCCESS: Python is connected to MySQL!")
        print("MySQL version:", connection.get_server_info())
    connection.close()
except mysql.connector.Error as error:
    print("FAILED:", error)