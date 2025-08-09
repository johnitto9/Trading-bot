#!/usr/bin/env python3
"""
Test específico para verificar el flujo completo de backtesting
desde frontend hasta backend.
"""
import asyncio
import sys
import os
import json
import uuid
from datetime import datetime, timedelta

# Ajustar path
sys.path.append(os.path.dirname(__file__))

from backend.app.core.logic import market_analyzer, BacktestEngine

async def test_full_backtest_flow():
    """Simula el flujo completo de backtest como lo haría el frontend"""
    print("🔬 Testing full backtest flow...")
    
    try:
        # 1. Simular request del frontend
        backtest_request = {
            "symbol": "BTC/USDT",
            "start_date": "2025-01-01", 
            "end_date": "2025-01-31",
            "strategy": "RSI_Crossover",
            "initial_capital": 10000
        }
        
        # 2. Generar ID único (como hace la API)
        backtest_id = str(uuid.uuid4())
        print(f"📋 Backtest ID: {backtest_id}")
        
        # 3. Ejecutar backtest (simulando background task)
        print("⚙️ Ejecutando backtest...")
        engine = BacktestEngine(market_analyzer)
        
        results = await engine.run_simple_backtest(
            backtest_request["symbol"],
            backtest_request["start_date"],
            backtest_request["end_date"],
            backtest_request["initial_capital"]
        )
        
        # 4. Formatear resultados como la API
        api_response = {
            "backtest_id": backtest_id,
            "status": "COMPLETED",
            "symbol": backtest_request["symbol"],
            "trades": results["trades"],
            "summary": {
                "total_trades": len(results["trades"]),
                "total_pnl": results["summary"]["total_pnl"],
                "win_rate": results["summary"]["win_rate"],
                "max_drawdown": results["summary"]["max_drawdown"],
                "sharpe_ratio": results["summary"]["sharpe_ratio"],
                "total_return_pct": results["summary"]["total_return_pct"],
                "strategy": backtest_request["strategy"],
                "period": f"{backtest_request['start_date']} to {backtest_request['end_date']}"
            }
        }
        
        # 5. Mostrar resultados
        print(f"✅ Status: {api_response['status']}")
        print(f"📊 Total Trades: {api_response['summary']['total_trades']}")
        print(f"💰 P&L: ${api_response['summary']['total_pnl']:.2f}")
        print(f"📈 Return: {api_response['summary']['total_return_pct']:.2f}%")
        print(f"🏆 Win Rate: {api_response['summary']['win_rate']:.1f}%")
        print(f"📉 Max Drawdown: {api_response['summary']['max_drawdown']:.2f}%")
        print(f"⚡ Sharpe Ratio: {api_response['summary']['sharpe_ratio']:.2f}")
        
        # 6. Verificar que cada trade tiene los campos necesarios
        if results["trades"]:
            sample_trade = results["trades"][0]
            required_fields = ["trade_type", "price", "quantity", "pnl", "timestamp", "strategy"]
            missing_fields = [field for field in required_fields if field not in sample_trade]
            
            if missing_fields:
                print(f"⚠️ Trade missing fields: {missing_fields}")
            else:
                print("✅ Trade format validated")
                print(f"📄 Sample trade: {json.dumps(sample_trade, indent=2, default=str)}")
        
        # 7. Test data que esperaría el frontend
        frontend_kpis = {
            "kpi-pnl": f"${api_response['summary']['total_pnl']:.2f}",
            "kpi-trades": str(api_response['summary']['total_trades']),
            "kpi-winrate": f"{api_response['summary']['win_rate']:.1f}%",
            "kpi-drawdown": f"{api_response['summary']['max_drawdown']:.1f}%", 
            "kpi-sharpe": f"{api_response['summary']['sharpe_ratio']:.2f}",
            "kpi-return": f"{api_response['summary']['total_return_pct']:.1f}%"
        }
        
        print("\n🎨 Frontend KPI format:")
        for kpi_id, value in frontend_kpis.items():
            print(f"   {kpi_id}: {value}")
        
        return True, api_response
        
    except Exception as e:
        print(f"❌ Error in backtest flow: {e}")
        import traceback
        traceback.print_exc()
        return False, None

def test_chart_data_format(trades_data):
    """Verifica que los datos estén en formato correcto para Chart.js"""
    print("\n📈 Testing chart data format...")
    
    try:
        if not trades_data:
            print("⚠️ No trades data to format")
            return False
        
        # Simular formateo para curva de capital (como en app.js)
        capital = 10000  # Capital inicial
        chart_labels = []
        chart_data = []
        
        for trade in trades_data[:10]:  # Primeros 10 trades
            pnl = float(trade.get('pnl', 0))
            capital += pnl
            
            # Formatear timestamp para chart
            timestamp = trade.get('timestamp', datetime.now())
            if isinstance(timestamp, str):
                timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            
            chart_labels.append(timestamp.strftime('%d/%m %H:%M'))
            chart_data.append(capital)
        
        print(f"✅ Chart labels: {len(chart_labels)} points")
        print(f"✅ Chart data range: ${min(chart_data):.2f} to ${max(chart_data):.2f}")
        print(f"📊 Sample labels: {chart_labels[:3]}...")
        
        return True
        
    except Exception as e:
        print(f"❌ Error formatting chart data: {e}")
        return False

def test_table_data_format(trades_data):
    """Verifica formato de datos para tabla HTML"""
    print("\n📋 Testing table data format...")
    
    try:
        if not trades_data:
            print("⚠️ No trades data for table")
            return False
        
        # Simular formateo para tabla (como en app.js)
        sample_trade = trades_data[0]
        
        # Campos esperados por la tabla
        table_row = {
            "timestamp": sample_trade.get('timestamp', ''),
            "type": sample_trade.get('trade_type', 'UNKNOWN'),
            "price": f"${float(sample_trade.get('price', 0)):,.2f}",
            "quantity": f"{float(sample_trade.get('quantity', 0)):.4f}",
            "pnl": f"${float(sample_trade.get('pnl', 0)):,.2f}",
            "rsi": sample_trade.get('rsi', '--')
        }
        
        print("✅ Table row format:")
        for field, value in table_row.items():
            print(f"   {field}: {value}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error formatting table data: {e}")
        return False

async def main():
    """Función principal de pruebas"""
    print("=" * 60)
    print("BACKTEST FLOW - END-TO-END TEST")
    print("=" * 60)
    
    # Test flujo completo
    success, results = await test_full_backtest_flow()
    
    if success and results:
        # Test formato de gráfico
        chart_ok = test_chart_data_format(results.get("trades", []))
        
        # Test formato de tabla
        table_ok = test_table_data_format(results.get("trades", []))
        
        print("\n" + "=" * 60)
        if success and chart_ok and table_ok:
            print("🎉 BACKTEST FLOW COMPLETO - TODO FUNCIONAL!")
            print("📊 El frontend puede procesar correctamente los datos del backend")
        else:
            print("⚠️ BACKTEST FLOW PARCIAL - ALGUNOS PROBLEMAS DE FORMATO")
        print("=" * 60)
    else:
        print("❌ BACKTEST FLOW FALLIDO")

if __name__ == "__main__":
    asyncio.run(main())