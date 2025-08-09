#!/usr/bin/env python3
"""
TradingBot v5.2 - Protocolo Océano - Startup Script
Direct Python launcher for the web application.
"""

import sys
import os
import subprocess
import asyncio

# Add current directory to Python path
sys.path.insert(0, os.getcwd())

# Set Windows event loop policy if on Windows
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

def main():
    print("🌊 TradingBot v5.2 - Protocolo Océano - Iniciando...")
    print("=" * 60)
    
    # Set environment variables
    os.environ["PYTHONPATH"] = os.getcwd()
    
    try:
        # Test basic imports first
        print("[1/3] Verificando imports básicos...")
        try:
            import web.main
            print("✅ Web module imported successfully")
        except Exception as e:
            print(f"⚠️  Warning en web module: {e}")
        
        print("[2/3] Verificando MarketDataManager...")
        try:
            from core.analysis.market_data.data_manager import MarketDataManager
            print("✅ MarketDataManager imported successfully")
        except Exception as e:
            print(f"⚠️  Warning en MarketDataManager: {e}")
        
        print("[3/3] Iniciando servidor web...")
        print()
        print("🚀 Servidor iniciando en:")
        print("   🌊 FRONTEND MODERNO: http://127.0.0.1:8000")
        print("   📚 API Docs:         http://127.0.0.1:8000/docs")
        print("   🔍 Health Check:     http://127.0.0.1:8000/health")
        print()
        print("✨ Funcionalidades disponibles:")
        print("   • Fear & Greed Index en tiempo real")
        print("   • Análisis de riesgo AI")
        print("   • Whale Activity Monitor")
        print("   • Backtesting avanzado")
        print("   • Paper Trading")
        print()
        print("Press Ctrl+C to stop")
        print("=" * 60)
        
        # Start uvicorn server
        subprocess.run([
            sys.executable, "-m", "uvicorn", 
            "web.main:app", 
            "--host", "127.0.0.1", 
            "--port", "8000", 
            "--reload"
        ])
        
    except KeyboardInterrupt:
        print("\n🌊 Servidor detenido. La gota regresa al océano...")
        
    except Exception as e:
        print(f"❌ Error durante el inicio: {e}")
        import traceback
        traceback.print_exc()
        return 1
        
    return 0

if __name__ == "__main__":
    sys.exit(main())