from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
import datetime

Base = declarative_base()

class LiveNewsArticle(Base):
    __tablename__ = "live_news_articles"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    url = Column(String, nullable=False)
    published_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    source = Column(String, nullable=True)  # Ej: 'CryptoPanic'
