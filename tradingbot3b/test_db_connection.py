"""
Test script to verify DB connection, print tables, and fail with clear error if connection fails.
Usage:
    python test_db_connection.py
"""
import os
from dotenv import load_dotenv
from sqlalchemy import inspect
from core.database.connection import engine

load_dotenv()

if not os.environ.get("RISK_DB_URL"):
    raise RuntimeError("RISK_DB_URL environment variable is not set. Please set it in your environment or .env file.")

try:
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print("[DB-SCHEMA] Tables present in the database:", tables)
    print("[DB-CONNECT] Connection to the database was successful!")
except Exception as e:
    print("[DB-ERROR] Failed to connect to the database:", e)
    raise
