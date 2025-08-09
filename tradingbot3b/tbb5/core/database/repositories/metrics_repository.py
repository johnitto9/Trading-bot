"""
MetricsRepository: PostgreSQL-backed implementation using SQLAlchemy ORM.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session
import os
from core.database.connection import get_db_session

Base = declarative_base()

class MetricsORM(Base):
    __tablename__ = 'metrics'
    id = Column(Integer, primary_key=True)
    metric_type = Column(String)
    value = Column(Float)
    description = Column(String)
    timestamp = Column(DateTime, default=datetime.utcnow)
    # Add more fields as needed

class MetricsRepository:
    """
    Repository for managing trading metrics using SQLAlchemy ORM.
    """
    def __init__(self):
        Base.metadata.create_all(bind=get_db_session().get_bind())

    async def add_metric(self, metric_data: Dict[str, Any]) -> int:
        """
        Add a new metric to the repository.
        Args:
            metric_data: Metric data to store
        Returns:
            ID of the new metric
        """
        session = get_db_session()
        try:
            metric = MetricsORM(
                metric_type=metric_data.get('metric_type'),
                value=metric_data.get('value'),
                description=metric_data.get('description'),
                timestamp=metric_data.get('timestamp', datetime.utcnow())
            )
            session.add(metric)
            session.commit()
            session.refresh(metric)
            return metric.id
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    async def get_metrics(self, metric_type: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get metrics from the repository.
        Args:
            metric_type: Optional type to filter by
            limit: Maximum number of metrics to return
        Returns:
            List of metrics
        """
        session = get_db_session()
        try:
            query = session.query(MetricsORM)
            if metric_type:
                query = query.filter(MetricsORM.metric_type == metric_type)
            results = query.order_by(MetricsORM.timestamp.desc()).limit(limit).all()
            return [
                {
                    'id': m.id,
                    'metric_type': m.metric_type,
                    'value': m.value,
                    'description': m.description,
                    'timestamp': m.timestamp
                }
                for m in results
            ]
        finally:
            session.close()
