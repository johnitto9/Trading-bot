#!/bin/bash
# Script de inicio para la Trading Platform

echo "🚀 Iniciando Trading Platform - Análisis Cuantitativo"

# Verificar Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 no encontrado. Por favor instalar Python 3.8+"
    exit 1
fi

# Verificar dependencias
echo "📦 Verificando dependencias..."
python3 -c "import fastapi, uvicorn" 2>/dev/null || {
    echo "⚠️  Instalando dependencias..."
    pip install -r trading_platform_requirements.txt
}

# Iniciar backend
echo "🔧 Iniciando backend en puerto 8002..."
cd backend/app && python3 main.py &
BACKEND_PID=$!

# Esperar a que el backend esté listo
sleep 3

# Verificar backend
if curl -s http://localhost:8001/health > /dev/null; then
    echo "✅ Backend iniciado exitosamente"
else
    echo "❌ Error iniciando backend"
    kill $BACKEND_PID 2>/dev/null
    exit 1
fi

echo "🌐 Frontend disponible en: frontend/index.html"
echo "📊 API disponible en: http://localhost:8001/api/docs"
echo "💓 Health check: http://localhost:8001/health"
echo ""
echo "Press Ctrl+C to stop..."

# Esperar señal de interrupción
trap 'echo "🛑 Deteniendo servicios..."; kill $BACKEND_PID 2>/dev/null; exit 0' INT
wait
