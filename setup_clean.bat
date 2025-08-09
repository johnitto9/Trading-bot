@echo off
chcp 65001 > nul
echo TRADINGBOT V5.2 - SETUP LIMPIO
echo ===============================================
echo.

:: Crear nueva venv limpia con nombre 'venv'
echo [1/4] Creando virtual environment limpio...
if exist venv (
    echo Eliminando venv anterior...
    rmdir /s /q venv
)
python -m venv venv
call venv\Scripts\activate.bat

echo.
echo [2/4] Actualizando pip...
python -m pip install --upgrade pip

echo.
echo [3/4] Instalando dependencias basicas...
pip install fastapi uvicorn
pip install requests aiohttp
pip install pandas numpy 
pip install ccxt python-binance
pip install ta
pip install python-dotenv
pip install aiofiles
pip install Jinja2
pip install plotly
pip install pyyaml
pip install sqlalchemy
pip install asyncpg
pip install psycopg2-binary
pip install beautifulsoup4

echo.
echo [4/4] Instalando dependencias opcionales...
pip install openai --no-deps
pip install pandas-ta --no-deps

echo.
echo [5/4] Configurando variables...
set PYTHONPATH=%CD%

echo.
echo Setup completado!
echo.
echo Ahora ejecuta: python start_app.py
echo.
pause