
from database import DatabaseManager

# Create database manager
db = DatabaseManager(
    host="localhost",
    user="root",
    password="",
    database="hotel_db",
    port=3306
)

try:
    db.connect()
    print("Successfully connected to MySQL!")

    # Check available tables
    tables = db.query("SHOW TABLES")

    print("\nAvailable tables:")
    for table in tables:
        print(table)

except Exception as e:
    print("Database connection failed:", e)

finally:
    db.close()
