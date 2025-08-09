@echo off
:: =============================================================================
:: TRADING PLATFORM - SCRIPT DE INICIO AUTOMATIZADO
:: Script profesional para demostración un-clic
:: =============================================================================

:: Configurar encoding y ventana
chcp 65001 >nul
title Trading Platform - Análisis Cuantitativo
color 0A

echo.
echo ╔════════════════════════════════════════════════════════════════════╗
echo ║             🚀 TRADING PLATFORM - ANÁLISIS CUANTITATIVO            ║
echo ║                        Sistema de Inicio Automatizado              ║
echo ╚════════════════════════════════════════════════════════════════════╝
echo.

:: =============================================================================
:: 1. VERIFICACIONES PREVIAS
:: =============================================================================

echo [1/6] 🔍 Verificando prerrequisitos del sistema...

:: Verificar que estamos en el directorio correcto
if not exist "backend\app\main.py" (
    echo ❌ ERROR: No se encontró backend\app\main.py
    echo    Por favor ejecute este script desde el directorio raíz del proyecto
    echo    Directorio actual: %CD%
    pause
    exit /b 1
)

:: Verificar Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ ERROR: Python no está instalado o no está en PATH
    echo    Por favor instale Python 3.8+ desde https://python.org
    pause
    exit /b 1
)

:: Verificar entorno virtual
if not exist "venv" (
    echo ❌ ERROR: No se encontró el entorno virtual 'venv'
    echo.
    echo 📋 INSTRUCCIONES DE CONFIGURACIÓN:
    echo    1. Crear entorno virtual: python -m venv venv
    echo    2. Activar entorno: venv\Scripts\activate
    echo    3. Instalar dependencias: pip install -r requirements.txt
    echo    4. Volver a ejecutar este script
    echo.
    pause
    exit /b 1
)

echo ✅ Prerrequisitos verificados correctamente
echo.

:: =============================================================================
:: 2. ACTIVACIÓN DEL ENTORNO VIRTUAL
:: =============================================================================

echo [2/6] 🐍 Activando entorno virtual de Python...

call venv\Scripts\activate
if %errorlevel% neq 0 (
    echo ❌ ERROR: No se pudo activar el entorno virtual
    echo    Verifique que venv\Scripts\activate.bat existe y es accesible
    pause
    exit /b 1
)

echo ✅ Entorno virtual activado
echo.

:: =============================================================================
:: 3. VERIFICACIÓN E INSTALACIÓN DE DEPENDENCIAS
:: =============================================================================

echo [3/6] 📦 Verificando dependencias de Python...

:: Verificar si FastAPI está instalado
python -c "import fastapi" >nul 2>&1
if %errorlevel% neq 0 (
    echo ⚠️  FastAPI no encontrado. Instalando dependencias...
    pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo ❌ ERROR: Fallo en la instalación de dependencias
        pause
        exit /b 1
    )
    echo ✅ Dependencias instaladas correctamente
) else (
    echo ✅ Dependencias ya están instaladas
)
echo.

:: =============================================================================
:: 4. INICIO DEL BACKEND FASTAPI
:: =============================================================================

echo [4/6] ⚡ Iniciando servidor backend FastAPI...

:: Cambiar al directorio del backend
cd backend\app

:: Iniciar el servidor en una nueva ventana
echo    Iniciando en puerto 8002...
start "Trading Platform Backend" python main.py

:: Esperar a que el servidor se inicie
echo    Esperando a que el servidor esté listo...
timeout /t 5 /nobreak >nul

:: Verificar que el servidor esté corriendo
curl -s http://localhost:8002/health >nul 2>&1
if %errorlevel% equ 0 (
    echo ✅ Backend iniciado correctamente en puerto 8002
) else (
    echo ⚠️  Backend iniciando... (puede tomar unos segundos adicionales)
)

:: Volver al directorio raíz
cd ..\..
echo.

:: =============================================================================
:: 5. APERTURA DEL FRONTEND
:: =============================================================================

echo [5/6] 🌐 Abriendo interfaz web del usuario...

:: Verificar que el archivo HTML existe
if not exist "frontend\index.html" (
    echo ❌ ERROR: No se encontró frontend\index.html
    pause
    exit /b 1
)

:: Abrir el frontend en el navegador predeterminado
start "" "frontend\index.html"

echo ✅ Frontend abierto en el navegador
echo.

:: =============================================================================
:: 6. INFORMACIÓN FINAL Y MONITOREO
:: =============================================================================

echo [6/6] 📊 Sistema completamente operativo
echo.
echo ╔════════════════════════════════════════════════════════════════════╗
echo ║                         ✅ SISTEMA INICIADO                        ║
echo ╚════════════════════════════════════════════════════════════════════╝
echo.
echo 🎯 ACCESOS RÁPIDOS:
echo    • Frontend Web:      file:///%CD%\frontend\index.html
echo    • API Backend:       http://localhost:8002/api
echo    • Documentación API: http://localhost:8002/api/docs
echo    • Health Check:      http://localhost:8002/health
echo.
echo 🔧 FUNCIONALIDADES ACTIVAS:
echo    • Dashboard de Trading en Tiempo Real
echo    • Módulo de Inteligencia de Mercado (Fear ^& Greed, Whale Alerts)
echo    • Sistema de Noticias en Vivo
echo    • Laboratorio de Backtesting con Estrategias Modulares
echo    • Paper Trading Simulator
echo.
echo 📈 CARACTERÍSTICAS TÉCNICAS:
echo    • API RESTful con FastAPI y documentación automática
echo    • Arquitectura modular de estrategias (Strategy Pattern)
echo    • Motor de backtesting con métricas avanzadas
echo    • Frontend responsivo con Chart.js
echo    • Sistema de gestión de riesgo integrado
echo.

:: =============================================================================
:: MONITOREO CONTINUO
:: =============================================================================

echo 🔍 MONITOREO DEL SISTEMA:
echo    El backend está corriendo en una ventana separada.
echo    Si necesita detener el sistema, cierre la ventana del backend.
echo.
echo ⚡ TIPS DE USO:
echo    1. El frontend se actualiza automáticamente cada 30 segundos
echo    2. Use el botón de refresh en cada sección para actualizaciones manuales
echo    3. Los backtests pueden tomar 2-5 segundos en completarse
echo    4. Revise la consola del backend para logs detallados
echo.

:: Esperar entrada del usuario antes de cerrar
echo 💡 Presione cualquier tecla para finalizar este script...
echo    (El sistema seguirá funcionando en segundo plano)
pause >nul

:: Mensaje final
echo.
echo 🎉 ¡Gracias por usar Trading Platform - Análisis Cuantitativo!
echo    Sistema desarrollado con arquitectura profesional y escalable.
echo.
echo    Para detener completamente el sistema:
echo    1. Cierre la ventana del navegador
echo    2. Cierre la ventana "Trading Platform Backend"
echo.
timeout /t 3 >nul

exit /b 0