"""
Script to create all required tables in the Render PostgreSQL database using SQLAlchemy.
Prints the list of tables after creation for confirmation.

Usage:
    python create_tables.py

Best practices:
- Ensure RISK_DB_URL is set in your environment or .env file before running.
- Never commit secrets to version control.
"""
import os
from dotenv import load_dotenv
from sqlalchemy import inspect
from core.database.connection import engine
from core.database.repositories.metrics_repository import Base as MetricsBase
from core.risk.repository import Base as RiskBase

load_dotenv()

if not os.environ.get("RISK_DB_URL"):
    raise RuntimeError("RISK_DB_URL environment variable is not set. Please set it in your environment or .env file.")

print(f"[DB-CONNECT] Using database URL: {os.environ['RISK_DB_URL']}")

# Create all tables for each module's Base
MetricsBase.metadata.create_all(bind=engine)
RiskBase.metadata.create_all(bind=engine)

inspector = inspect(engine)
tables = inspector.get_table_names()
print("[DB-SCHEMA] Tables present in the database:", tables)
