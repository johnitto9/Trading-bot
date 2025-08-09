import os
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from dotenv import load_dotenv

# Cargar variables de entorno desde .env en la RAÍZ DEL PROYECTO
load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

# Intenta usar la variable esperada por tu microservicio
pg_url = os.getenv('DATABASE_URL')
if not pg_url:
    # Prueba con nombres alternativos que tienes en tu .env
    pg_url = os.getenv('RISK_DB_URL')

if not pg_url:
    print("[ERROR] No se encontró ninguna variable de conexión a la base de datos (DATABASE_URL o RISK_DB_URL)")
    exit(1)

print(f"[INFO] Usando cadena de conexión: {pg_url}")

try:
    engine = create_engine(pg_url, pool_pre_ping=True)
    with engine.connect() as conn:
        print("[OK] Conexión exitosa a la base de datos!")
        result = conn.execute(text("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname != 'pg_catalog' AND schemaname != 'information_schema';"))
        tablas = [row[0] for row in result]
        print(f"[INFO] Tablas encontradas: {tablas}")
        # Test de escritura/lectura opcional
        # conn.execute(text("CREATE TABLE IF NOT EXISTS test_conexion (id serial PRIMARY KEY, ts timestamp DEFAULT now())"))
        # conn.execute(text("INSERT INTO test_conexion DEFAULT VALUES"))
        # r = conn.execute(text("SELECT count(*) FROM test_conexion"))
        # print(f"[INFO] Filas en test_conexion: {r.scalar()}")
except SQLAlchemyError as e:
    print(f"[ERROR] Falló la conexión a la base de datos: {e}")
    exit(2)

print("[TEST PASSED] La base de datos está activa y responde correctamente.")
