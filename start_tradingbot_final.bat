@echo off
title TradingBot v5.2 - Protocolo Oceano
color 0A

echo.
echo ===============================================
echo TRADINGBOT V5.2 - PROTOCOLO OCEANO 
echo ===============================================
echo.

cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python no encontrado
    echo   Instala Python desde https://python.org
    pause
    exit /b 1
)

echo Python detectado

:: PASO 1: ASEGURAR QUE TENEMOS VENV ACTIVO
echo.
echo [1/3] Configurando virtual environment...

if defined VIRTUAL_ENV (
    echo Virtual environment ya activo: %VIRTUAL_ENV%
    goto :force_venv_activation
)

if exist "venv\Scripts\activate.bat" (
    echo Activando virtual environment existente...
    call venv\Scripts\activate.bat
    goto :force_venv_activation
)

echo Creando nuevo virtual environment...
python -m venv venv
if errorlevel 1 (
    echo ERROR: No se pudo crear el virtual environment
    pause
    exit /b 1
)

echo Activando nuevo virtual environment...
call venv\Scripts\activate.bat

:force_venv_activation
:: Forzar que pip use el venv correctamente
set PIP_USER=false
set PIP_PREFIX=
set PIP_TARGET=
set PYTHONNOUSERSITE=1

echo Virtual environment configurado correctamente!
echo Python path: %VIRTUAL_ENV%

:: PASO 2: INSTALAR DEPENDENCIAS FORZANDO VENV
echo.
echo [2/3] Instalando dependencias en virtual environment...

:: Usar la ruta completa del pip del venv
set VENV_PIP=%VIRTUAL_ENV%\Scripts\pip.exe

:: Actualizar pip del venv
%VENV_PIP% install --upgrade pip

:: Instalar todas las dependencias de una vez para resolver conflictos
echo Instalando todas las dependencias...
%VENV_PIP% install fastapi uvicorn starlette
%VENV_PIP% install "numpy>=1.21,<2.0" pandas requests aiohttp
%VENV_PIP% install ccxt python-binance
%VENV_PIP% install ta pandas-ta
%VENV_PIP% install sqlalchemy psycopg2-binary asyncpg
%VENV_PIP% install python-dotenv aiofiles Jinja2 plotly pyyaml beautifulsoup4

echo Dependencias instaladas en venv!

:: PASO 3: VERIFICAR INSTALACION Y INICIAR
echo.
echo [3/3] Verificando instalacion e iniciando...

:: Verificar que las dependencias criticas estan en el venv
%VIRTUAL_ENV%\Scripts\python.exe -c "import fastapi, uvicorn, plotly; print('Dependencias OK')"
if errorlevel 1 (
    echo ERROR: Dependencias no instaladas correctamente
    pause
    exit /b 1
)

set PYTHONPATH=%CD%

echo.
echo Iniciando TradingBot desde virtual environment...
echo   Frontend: http://127.0.0.1:8000
echo   API Docs: http://127.0.0.1:8000
echo   Virtual Env: %VIRTUAL_ENV%
echo.
echo Presiona Ctrl+C para detener
echo.

:: Usar python del venv directamente y forzar la carga del .env
%VIRTUAL_ENV%\Scripts\python.exe -m uvicorn web.main:app --host 127.0.0.1 --port 8000 --reload --env-file .env

echo.
echo Servidor detenido. La gota regresa al oceano...
pause
