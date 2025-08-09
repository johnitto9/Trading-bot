#!/usr/bin/env python3
"""
Script de prueba para verificar la integración del backend.
Ejecuta pruebas básicas de los endpoints principales.
"""
import asyncio
import aiohttp
import json
import sys
from datetime import datetime, timedelta

API_BASE = "http://localhost:8001"

async def test_health_check():
    """Probar endpoint de salud"""
    print("🔍 Testing health check...")
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{API_BASE}/health") as response:
                if response.status == 200:
                    data = await response.json()
                    print("✅ Health check passed:", data)
                    return True
                else:
                    print(f"❌ Health check failed with status: {response.status}")
                    return False
    except Exception as e:
        print(f"❌ Health check error: {e}")
        return False

async def test_market_intelligence():
    """Probar endpoint de inteligencia de mercado"""
    print("\n🔍 Testing market intelligence...")
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{API_BASE}/api/market-intelligence") as response:
                if response.status == 200:
                    data = await response.json()
                    print("✅ Market intelligence test passed:")
                    print(f"   Fear & Greed: {data['fear_greed_index']['value']} ({data['fear_greed_index']['classification']})")
                    print(f"   Risk Assessment: {data['market_analysis']['risk_assessment']}")
                    print(f"   Recommendation: {data['market_analysis']['recommendation']}")
                    print(f"   Whale Alerts: {len(data['whale_alerts'])} alerts")
                    return True
                else:
                    print(f"❌ Market intelligence failed with status: {response.status}")
                    return False
    except Exception as e:
        print(f"❌ Market intelligence error: {e}")
        return False

async def test_backtest_flow():
    """Probar flujo completo de backtesting"""
    print("\n🔍 Testing backtest flow...")
    try:
        # Configurar fechas
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)
        
        backtest_request = {
            "symbol": "BTCUSDT",
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": end_date.strftime("%Y-%m-%d"),
            "strategy": "RSI_Crossover",
            "initial_capital": 10000
        }
        
        async with aiohttp.ClientSession() as session:
            # Iniciar backtest
            print("  📤 Starting backtest...")
            async with session.post(
                f"{API_BASE}/api/backtest",
                json=backtest_request
            ) as response:
                if response.status != 200:
                    print(f"❌ Failed to start backtest: {response.status}")
                    text = await response.text()
                    print(f"   Response: {text}")
                    return False
                
                data = await response.json()
                backtest_id = data["backtest_id"]
                print(f"  ✅ Backtest started with ID: {backtest_id}")
            
            # Esperar y verificar progreso
            print("  ⏳ Waiting for backtest completion...")
            max_attempts = 12
            for attempt in range(max_attempts):
                await asyncio.sleep(5)  # Esperar 5 segundos
                
                # Verificar estado
                async with session.get(f"{API_BASE}/api/backtest-status/{backtest_id}") as response:
                    if response.status == 200:
                        status_data = await response.json()
                        status = status_data["status"]
                        print(f"    Status: {status}")
                        
                        if status == "COMPLETED":
                            print("  ✅ Backtest completed successfully!")
                            
                            # Obtener trades
                            async with session.get(f"{API_BASE}/api/backtest-trades/{backtest_id}") as trades_response:
                                if trades_response.status == 200:
                                    trades_data = await trades_response.json()
                                    trades = trades_data.get("trades", [])
                                    summary = trades_data.get("summary", {})
                                    
                                    print(f"  📊 Backtest Results:")
                                    print(f"     Total Trades: {summary.get('total_trades', 0)}")
                                    print(f"     Total PnL: ${summary.get('total_pnl', 0):.2f}")
                                    print(f"     Win Rate: {summary.get('win_rate', 0):.1f}%")
                                    print(f"     Max Drawdown: {summary.get('max_drawdown', 0):.1f}%")
                                    print(f"     Sharpe Ratio: {summary.get('sharpe_ratio', 0):.2f}")
                                    
                                    return True
                                else:
                                    print(f"❌ Failed to get trades: {trades_response.status}")
                                    return False
                            
                        elif status == "FAILED":
                            print(f"❌ Backtest failed: {status_data.get('details', {}).get('error', 'Unknown error')}")
                            return False
                    else:
                        print(f"❌ Failed to get status: {response.status}")
                        return False
            
            print("❌ Backtest timeout - took too long to complete")
            return False
            
    except Exception as e:
        print(f"❌ Backtest flow error: {e}")
        return False

async def test_whale_alerts():
    """Probar endpoint de alertas de ballenas"""
    print("\n🔍 Testing whale alerts...")
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{API_BASE}/api/whale-alerts?limit=5") as response:
                if response.status == 200:
                    data = await response.json()
                    alerts = data.get("alerts", [])
                    print(f"✅ Whale alerts test passed: {len(alerts)} alerts retrieved")
                    print(f"   Source: {data.get('source', 'unknown')}")
                    if alerts:
                        print(f"   Sample alert: {alerts[0]['symbol']} - {alerts[0]['activity']}")
                    return True
                else:
                    print(f"❌ Whale alerts failed with status: {response.status}")
                    return False
    except Exception as e:
        print(f"❌ Whale alerts error: {e}")
        return False

async def main():
    """Ejecutar todas las pruebas"""
    print("🚀 Starting Trading Platform Integration Tests")
    print("=" * 50)
    
    tests = [
        ("Health Check", test_health_check),
        ("Market Intelligence", test_market_intelligence),
        ("Whale Alerts", test_whale_alerts),
        ("Backtest Flow", test_backtest_flow),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            result = await test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} crashed: {e}")
            results.append((test_name, False))
    
    # Resumen
    print("\n" + "=" * 50)
    print("📋 TEST SUMMARY:")
    passed = 0
    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"   {status}: {test_name}")
        if result:
            passed += 1
    
    print(f"\nResults: {passed}/{len(tests)} tests passed")
    
    if passed == len(tests):
        print("🎉 All tests passed! Integration is working correctly.")
        return 0
    else:
        print("⚠️  Some tests failed. Please check the backend configuration.")
        return 1

if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n⏹️  Tests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Test runner crashed: {e}")
        sys.exit(1)