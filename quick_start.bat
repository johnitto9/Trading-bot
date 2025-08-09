@echo off
echo INICIO RAPIDO - TRADINGBOT V5.2
echo.

:: Arreglar errores de sintaxis primero
echo [0] Arreglando errores de sintaxis...
python fix_python_syntax.py
echo.

:: Ejecutar script principal
echo [1] Iniciando script completo...
call start_tradingbot.bat

pause