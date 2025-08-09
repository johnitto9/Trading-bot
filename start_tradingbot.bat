@echo off
setlocal enabledelayedexpansion
color 0A
title TradingBot v5.2 - Protocolo Oceano

echo.
echo ===============================================================
echo TRADINGBOT V5.2 - PROTOCOLO OCEANO - STARTUP SCRIPT
echo ===============================================================
echo.

:: Variables principales
set VENV_NAME=venv
set REQUIREMENTS_FILE=requirements-final.txt
set APP_MODULE=web.main:app
set APP_HOST=127.0.0.1
set APP_PORT=8000

:: ===============================================================
:: 1. VERIFICAR PYTHON INSTALADO
:: ===============================================================
echo [1/7] Verificando Python...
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
echo [2/7] Verificando entorno virtual...

if exist "%VENV_NAME%\Scripts\activate.bat" (
    echo OK: Virtual environment encontrado
) else (
    echo WARN: Virtual environment no encontrado. Creando...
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
echo [3/7] Activando entorno virtual...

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
:: 4. VERIFICAR/INSTALAR DEPENDENCIAS
:: ===============================================================
echo.
echo [4/7] Verificando dependencias...

:: Verificar si requirements-final.txt existe
if not exist "%REQUIREMENTS_FILE%" (
    echo ERROR: Archivo %REQUIREMENTS_FILE% no encontrado
    pause
    exit /b 1
)

:: Verificar algunas dependencias clave
python -c "import fastapi, uvicorn, asyncpg" >nul 2>&1
if errorlevel 1 (
    echo WARN: Dependencias faltantes. Instalando desde %REQUIREMENTS_FILE%...
    pip install --upgrade pip
    pip install -r %REQUIREMENTS_FILE%
    if errorlevel 1 (
        echo ERROR: Error instalando dependencias
        echo    Revisar %REQUIREMENTS_FILE% para paquetes incompatibles
        pause
        exit /b 1
    )
    echo OK: Dependencias instaladas exitosamente
) else (
    echo OK: Dependencias principales ya instaladas
)

:: ===============================================================
:: 5. VERIFICAR BASE DE DATOS
:: ===============================================================
echo.
echo [5/7] Verificando base de datos...

:: Verificar si Docker esta corriendo
docker info >nul 2>&1
if errorlevel 1 (
    echo ERROR: Docker no esta corriendo o no esta instalado
    echo    Por favor inicia Docker Desktop o instala Docker
    echo    Continuar sin base de datos? (Modo de prueba limitado)
    set /p choice="Continuar? (s/n): "
    if /i not "!choice!"=="s" exit /b 1
    echo WARN: Continuando sin base de datos...
) else (
    echo OK: Docker detectado
    
    :: Verificar si el contenedor de la base de datos existe y esta corriendo
    docker ps --format "table {{.Names}}" | findstr "tradingbot5-db-1" >nul
    if errorlevel 1 (
        echo WARN: Contenedor de base de datos no encontrado. Iniciando...
        docker-compose up -d db
        if errorlevel 1 (
            echo ERROR: Error iniciando base de datos
            echo    Verificar docker-compose.yml
            set /p choice="Continuar sin base de datos? (s/n): "
            if /i not "!choice!"=="s" exit /b 1
        ) else (
            echo OK: Base de datos iniciada exitosamente
        )
    ) else (
        echo OK: Base de datos ya corriendo
    )
)

:: ===============================================================
:: 6. CONFIGURAR PYTHON PATH
:: ===============================================================
echo.
echo [6/7] Configurando Python Path...

:: Configurar PYTHONPATH para resolver imports relativos
set PYTHONPATH=%CD%;%PYTHONPATH%
echo OK: PYTHONPATH configurado: %CD%

:: ===============================================================
:: 7. VERIFICAR PUERTO Y INICIAR APLICACIÓN
:: ===============================================================
echo.
echo [7/7] Iniciando TradingBot...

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
echo INICIANDO TRADINGBOT V5.2 - PROTOCOLO OCEANO ACTIVADO
echo ===============================================================
echo.
echo Dashboard URL: http://%APP_HOST%:%APP_PORT%
echo API Docs: http://%APP_HOST%:%APP_PORT%/docs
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
echo ¿Deseas detener tambien la base de datos?
set /p stop_db="Detener base de datos? (s/n): "
if /i "!stop_db!"=="s" (
    docker-compose stop db
    echo OK: Base de datos detenida
)

echo.
echo Gracias por usar TradingBot v5.2 - Protocolo Oceano
echo    La gota de datos regresa al oceano...
pause