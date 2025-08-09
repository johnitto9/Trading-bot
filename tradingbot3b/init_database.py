import asyncio
from web.news_db import init_db

async def main():
    print("Inicializando la base de datos y creando tablas...")
    await init_db()
    print("¡Tablas creadas exitosamente!")

if __name__ == "__main__":
    asyncio.run(main())