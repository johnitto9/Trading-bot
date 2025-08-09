from sqlalchemy import Column, Integer, String, Float, DateTime, JSON, BigInteger
from .database import Base
import datetime

class WhaleOverview(Base):
    __tablename__ = "whale_overview"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    data = Column(JSON, nullable=False)  # Dict con todas las métricas

class WhaleActivity(Base):
    __tablename__ = "whale_activity"
    id = Column(BigInteger, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    address = Column(String, index=True)
    symbol = Column(String, index=True)
    activity = Column(String)
    position = Column(String)
    price = Column(String)
    time_str = Column(String)
    hash = Column(String, unique=True, index=True)

class WhaleTopPosition(Base):
    __tablename__ = "whale_top_positions"
    id = Column(BigInteger, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    user = Column(String, index=True)
    symbol = Column(String, index=True)
    side = Column(String)
    position = Column(String)
    entry_price = Column(String)
    extra = Column(JSON)  # Otros campos de la fila
    hash = Column(String, unique=True, index=True)

class NewsArticle(Base):
    __tablename__ = "news_articles"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    url = Column(String, nullable=False)
    published_at = Column(DateTime, nullable=False)
    hash = Column(String, unique=True, index=True)
