# core/risk/repository.py

"""
RiskRepository: PostgreSQL-backed implementation using SQLAlchemy ORM.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from sqlalchemy import create_engine, Column, Integer, Float, String, Boolean, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os

# Use environment variables or config for DB connection
from dotenv import load_dotenv
load_dotenv()
DATABASE_URL = os.environ.get("RISK_DB_URL")
if not DATABASE_URL:
    raise RuntimeError("RISK_DB_URL environment variable is not set. Please set it in your environment or .env file.")
print(f"[DB-CONNECT] Using database URL: {DATABASE_URL}")

Base = declarative_base()
# Best practice: Never hardcode secrets, always use env vars or secret managers.
class RiskMetricsORM(Base):
    __tablename__ = 'risk_metrics'
    id = Column(Integer, primary_key=True)
    level = Column(Float)
    description = Column(String)
    timestamp = Column(DateTime, default=datetime.utcnow)
    # Add more fields as needed

class RiskSettingsORM(Base):
    __tablename__ = 'risk_settings'
    id = Column(Integer, primary_key=True)
    max_drawdown_percentage = Column(Float)
    max_position_size = Column(Float)
    leverage = Column(Float)
    sentiment_risk_threshold = Column(Float)
    advanced_risk_threshold = Column(Float)
    circuit_breaker_enabled = Column(Boolean)
    dynamic_position_sizing = Column(Boolean)
    trailing_stop_enabled = Column(Boolean)
    portfolio_risk_monitoring = Column(Boolean)
    timestamp = Column(DateTime, default=datetime.utcnow)
    # Add more fields as needed

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
# Table creation should be handled by a migration/init script, not at import time.


class RiskRepository:
    """
    RiskRepository: Handles risk operations with PostgreSQL via SQLAlchemy ORM.
    """
    def __init__(self, config=None, pool=None):
        self.config = config

    async def add_risk_metrics(self, metrics: Any) -> int:
        """
        Add new risk metrics to the database.
        Args:
            metrics: RiskMetrics object to save
        Returns:
            ID of the inserted metrics row
        """
        session = SessionLocal()
        try:
            metrics_orm = RiskMetricsORM(
                level=metrics.level,
                description=getattr(metrics, 'description', None),
                timestamp=getattr(metrics, 'timestamp', datetime.utcnow())
            )
            session.add(metrics_orm)
            session.commit()
            session.refresh(metrics_orm)
            return metrics_orm.id
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    async def get_risk_metrics(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get historical risk metrics from the database.
        Args:
            limit: Max number of records
        Returns:
            List of risk metrics dicts
        """
        session = SessionLocal()
        try:
            results = session.query(RiskMetricsORM).order_by(RiskMetricsORM.timestamp.desc()).limit(limit).all()
            return [
                {
                    'id': r.id,
                    'level': r.level,
                    'description': r.description,
                    'timestamp': r.timestamp
                }
                for r in results
            ]
        finally:
            session.close()

    async def save_risk_settings(self, settings: Any) -> int:
        """
        Save risk settings to the database.
        Args:
            settings: RiskSettings object
        Returns:
            ID of the inserted settings row
        """
        session = SessionLocal()
        try:
            settings_orm = RiskSettingsORM(
                max_drawdown_percentage=settings.max_drawdown_percentage,
                max_position_size=settings.max_position_size,
                leverage=settings.leverage,
                sentiment_risk_threshold=settings.sentiment_risk_threshold,
                advanced_risk_threshold=settings.advanced_risk_threshold,
                circuit_breaker_enabled=settings.circuit_breaker_enabled,
                dynamic_position_sizing=settings.dynamic_position_sizing,
                trailing_stop_enabled=settings.trailing_stop_enabled,
                portfolio_risk_monitoring=settings.portfolio_risk_monitoring,
                timestamp=datetime.utcnow()
            )
            session.add(settings_orm)
            session.commit()
            session.refresh(settings_orm)
            return settings_orm.id
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    async def get_current_risk_settings(self) -> Dict[str, Any]:
        """
        Get the most recent risk settings from the database, or default if none exist.
        Returns:
            Dict of current risk settings
        """
        session = SessionLocal()
        try:
            result = session.query(RiskSettingsORM).order_by(RiskSettingsORM.timestamp.desc()).first()
            if not result:
                return {
                    'id': 0,
                    'max_drawdown_percentage': 5.0,
                    'max_position_size': 0.25,
                    'leverage': 1.0,
                    'sentiment_risk_threshold': 0.7,
                    'advanced_risk_threshold': 0.8,
                    'circuit_breaker_enabled': True,
                    'dynamic_position_sizing': True,
                    'trailing_stop_enabled': True,
                    'portfolio_risk_monitoring': True,
                    'timestamp': datetime.now(timezone.utc)
                }
            return {
                'id': result.id,
                'max_drawdown_percentage': result.max_drawdown_percentage,
                'max_position_size': result.max_position_size,
                'leverage': result.leverage,
                'sentiment_risk_threshold': result.sentiment_risk_threshold,
                'advanced_risk_threshold': result.advanced_risk_threshold,
                'circuit_breaker_enabled': result.circuit_breaker_enabled,
                'dynamic_position_sizing': result.dynamic_position_sizing,
                'trailing_stop_enabled': result.trailing_stop_enabled,
                'portfolio_risk_monitoring': result.portfolio_risk_monitoring,
                'timestamp': result.timestamp
            }
        finally:
            session.close()