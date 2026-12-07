import os
import hashlib
import secrets
import getpass
import mysql.connector
from dotenv import load_dotenv

load_dotenv()


def make_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), 100000
    ).hex()
    return f"{salt}${digest}"


def check_hash(password, stored):
    salt = stored.split("$")[0]
    return secrets.compare_digest(make_hash(password, salt), stored)


def connect():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database="store_db",
    )


def create_user():
    username = input("Username: ").strip()
    full_name = input("Full name: ").strip()
    role = input("Role (Admin or Cashier): ").strip().capitalize()
    password = getpass.getpass("Password (hidden while typing): ")

    if role not in ("Admin", "Cashier") or not username or not password:
        print("Invalid input. Nothing saved.")
        return

    connection = connect()
    cursor = connection.cursor()
    try:
        cursor.execute(
            "INSERT INTO admin (username, password_hash, full_name, role) "
            "VALUES (%s, %s, %s, %s)",
            (username, make_hash(password), full_name, role),
        )
        connection.commit()
        print("SUCCESS: user created")
    except mysql.connector.IntegrityError:
        print("That username already exists.")
    finally:
        cursor.close()
        connection.close()


def login():
    username = input("Username: ").strip()
    password = getpass.getpass("Password: ")

    connection = connect()
    cursor = connection.cursor()
    cursor.execute(
        "SELECT password_hash, full_name, role FROM admin WHERE username = %s",
        (username,),
    )
    row = cursor.fetchone()
    cursor.close()
    connection.close()

    if row and check_hash(password, row[0]):
        print(f"LOGIN OK. Welcome {row[1]} ({row[2]})")
    else:
        print("LOGIN FAILED: wrong username or password")


while True:
    print("\n1) Create user   2) Login   3) Exit")
    choice = input("Choose: ").strip()
    try:
        if choice == "1":
            create_user()
        elif choice == "2":
            login()
        elif choice == "3":
            break
        else:
            print("Please type 1, 2 or 3")
    except mysql.connector.Error as error:
        print("FAILED:", error)