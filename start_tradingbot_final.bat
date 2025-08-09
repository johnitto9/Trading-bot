@echo off
chcp 65001 > nul
setlocal enabledelayedexpansion
color 0A
title TradingBot v5.2 - Protocolo Oceano - Frontend Moderno

echo.
echo ===============================================================
echo TRADINGBOT V5.2 - PROTOCOLO OCEANO - FRONTEND MODERNO
echo ===============================================================
echo.

:: Variables principales
set VENV_NAME=venv
set APP_MODULE=web.main:app
set APP_HOST=127.0.0.1
set APP_PORT=8080

:: ===============================================================
:: 1. VERIFICAR PYTHON INSTALADO
:: ===============================================================
echo [1/6] Verificando Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python no esta instalado o no esta en el PATH del sistema
    echo    Por favor instala Python desde https://python.org
    pause
    exit /b 1
)

for /f "tokens=*" %%i in ('python --version') do set PYTHON_VERSION=%%i
echo OK: %PYTHON_VERSION% detectado

:: ===============================================================
:: 2. VERIFICAR/CREAR VIRTUAL ENVIRONMENT
:: ===============================================================
echo.
echo [2/6] Verificando entorno virtual...

if exist "%VENV_NAME%\Scripts\activate.bat" (
    echo OK: Virtual environment encontrado
) else (
    echo WARN: Virtual environment no encontrado. Creando...
    if exist %VENV_NAME% (
        echo Eliminando venv anterior...
        rmdir /s /q %VENV_NAME%
    )
    python -m venv %VENV_NAME%
    if errorlevel 1 (
        echo ERROR: Error creando virtual environment
        pause
        exit /b 1
    )
    echo OK: Virtual environment creado exitosamente
)

:: ===============================================================
:: 3. ACTIVAR VIRTUAL ENVIRONMENT
:: ===============================================================
echo.
echo [3/6] Activando entorno virtual...

if defined VIRTUAL_ENV (
    echo OK: Virtual environment ya activo: %VIRTUAL_ENV%
) else (
    call %VENV_NAME%\Scripts\activate.bat
    if errorlevel 1 (
        echo ERROR: Error activando virtual environment
        pause
        exit /b 1
    )
    echo OK: Virtual environment activado
)

:: ===============================================================
:: 4. ACTUALIZAR PIP E INSTALAR DEPENDENCIAS COMPLETAS
:: ===============================================================
echo.
echo [4/6] Instalando TODAS las dependencias necesarias...

echo Actualizando pip...
python -m pip install --upgrade pip

echo Instalando dependencias core...
pip install fastapi uvicorn starlette

echo Instalando librerias de datos...
pip install pandas numpy requests aiohttp

echo Instalando conectores de base de datos...
pip install sqlalchemy psycopg2-binary asyncpg

echo Instalando APIs crypto...
pip install ccxt python-binance

echo Instalando analisis tecnico...
pip install ta pandas-ta

echo Instalando utilidades...
pip install python-dotenv aiofiles Jinja2 plotly pyyaml beautifulsoup4

echo Instalando dependencias opcionales...
pip install openai --no-deps || echo "OpenAI opcional - continuando"

if errorlevel 1 (
    echo WARN: Algunas dependencias opcionales no se instalaron
    echo       La aplicacion funcionara con funcionalidad limitada
) else (
    echo OK: Dependencias instaladas exitosamente
)

:: ===============================================================
:: 5. CONFIGURAR PYTHON PATH
:: ===============================================================
echo.
echo [5/6] Configurando Python Path...

set PYTHONPATH=%CD%;%PYTHONPATH%
echo OK: PYTHONPATH configurado: %CD%

:: ===============================================================
:: 6. VERIFICAR PUERTO Y INICIAR APLICACIÓN
:: ===============================================================
echo.
echo [6/6] Iniciando TradingBot - Frontend Moderno...

:: Verificar si el puerto esta en uso
netstat -an | findstr ":%APP_PORT% " >nul
if not errorlevel 1 (
    echo WARN: Puerto %APP_PORT% ya esta en uso
    echo    Matando procesos que usan el puerto...
    
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%APP_PORT% "') do (
        taskkill /F /PID %%a >nul 2>&1
    )
    
    timeout /t 2 /nobreak >nul
    echo OK: Puerto %APP_PORT% liberado
)

echo.
echo ===============================================================
echo INICIANDO TRADINGBOT V5.2 - FRONTEND MODERNO VANILLA JS
echo ===============================================================
echo.
echo Frontend Moderno: http://%APP_HOST%:%APP_PORT%
echo API Docs:         http://%APP_HOST%:%APP_PORT%/docs
echo Health Check:     http://%APP_HOST%:%APP_PORT%/health
echo.
echo Caracteristicas del Frontend Moderno:
echo   + Fear and Greed Index en tiempo real
echo   + Whale Activity Monitor  
echo   + Risk Assessment AI
echo   + Graficos OHLC avanzados con Chart.js
echo   + Laboratorio de Backtesting completo
echo   + Paper Trading controls
echo   + Live News feeds
echo.
echo Presiona Ctrl+C para detener el servidor
echo.

:: Iniciar la aplicación
uvicorn %APP_MODULE% --host %APP_HOST% --port %APP_PORT% --reload

:: ===============================================================
:: CLEANUP AL SALIR
:: ===============================================================
echo.
echo Servidor detenido
echo.
echo Gracias por usar TradingBot v5.2 - Protocolo Oceano
echo    La gota de datos regresa al oceano del frontend moderno...
pause