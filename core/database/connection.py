"""
Database connection manager using SQLAlchemy ORM (PostgreSQL).
"""

"""
Database connection manager using SQLAlchemy ORM (PostgreSQL).

Best Practices:
- Always set RISK_DB_URL via environment variable or .env file at project root.
- Never hardcode secrets in code or commit them to version control.
- Use secret managers or deployment environment configs for production.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from dotenv import load_dotenv

# Load .env file if present (python-dotenv)
load_dotenv()

DATABASE_URL = os.environ.get("RISK_DB_URL")
if not DATABASE_URL:
    raise RuntimeError("RISK_DB_URL environment variable is not set. Please set it in your environment or .env file.")

print(f"[DB-CONNECT] Using database URL: {DATABASE_URL}")
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db_session() -> Session:
    """
    Get a new SQLAlchemy session.
    Returns:
        SQLAlchemy Session object
    """
    return SessionLocal()
