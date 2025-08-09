@echo off
echo Instalando dependencias basicas...

pip install fastapi uvicorn
pip install requests pandas numpy
pip install ccxt python-binance
pip install python-dotenv aiofiles
pip install Jinja2 plotly pyyaml
pip install sqlalchemy psycopg2-binary
pip install ta beautifulsoup4

echo.
echo Dependencias instaladas!
echo Ahora ejecuta: launch.bat
pause