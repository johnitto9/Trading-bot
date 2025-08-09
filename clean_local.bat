@echo off
echo Limpiando instalaciones locales de Python...

pip uninstall -y fastapi uvicorn pydantic starlette
pip uninstall -y pandas numpy requests aiohttp
pip uninstall -y ccxt python-binance ta
pip uninstall -y sqlalchemy psycopg2-binary
pip uninstall -y python-dotenv aiofiles Jinja2 plotly pyyaml beautifulsoup4

echo Listo! Ahora usa launch.bat para instalar todo en venv
pause