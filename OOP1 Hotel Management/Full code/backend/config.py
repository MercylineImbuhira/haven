"""Database settings. Override with environment variables, e.g.
   export HOTEL_DB_PASSWORD=secret
"""
import os

DB_CONFIG = {
    "host": os.environ.get("HOTEL_DB_HOST", "localhost"),
    "port": int(os.environ.get("HOTEL_DB_PORT", "3306")),
    "user": os.environ.get("HOTEL_DB_USER", "root"),
    "password": os.environ.get("HOTEL_DB_PASSWORD", ""),
    "database": os.environ.get("HOTEL_DB_NAME", "hotel_db"),
}
