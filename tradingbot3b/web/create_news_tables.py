from news_models import Base
from news_db import engine

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    print("Tablas de noticias creadas")
