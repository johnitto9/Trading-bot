# Whale Scraper Microservice

Este microservicio realiza scraping de datos de ballenas (Whale Data) desde Coinglass Hyperliquid, guarda los resultados en PostgreSQL y expone un endpoint `/api/whales` para la integración con el dashboard web.

## ¿Qué hace?
- Scrapea overview, actividad de ballenas y top positions cada 20 minutos automáticamente.
- Deduplica y mantiene historial limitado.
- Guarda los datos en PostgreSQL (usa SQLAlchemy).
- Expone los datos vía FastAPI (`/api/whales`).

## Instalación

1. Instala las dependencias:
   ```bash
   pip install -r requirements.txt
   playwright install
   ```
2. Configura la URL de la base de datos PostgreSQL en un archivo `.env` en la raíz del proyecto:
   ```env
   DATABASE_URL=postgresql+psycopg2://usuario:password@host:puerto/nombre_db
   ```
3. Ejecuta el microservicio:
   ```bash
   python -m whale_scraper.main
   ```

## Estructura de archivos
- `database.py`: Conexión y base SQLAlchemy
- `models.py`: Modelos para overview, whale_activity y top_positions
- `scraper.py`: Scraping y deduplicación
- `scheduler.py`: Tarea periódica con APScheduler
- `main.py`: FastAPI app + endpoint `/api/whales`

## Notas
- Si ya tienes una base de datos PostgreSQL en uso, solo ajusta la URL de conexión.
- Puedes modificar los modelos según tus necesidades.
- Si necesitas cambiar el intervalo de scraping, edita `scheduler.py`.
