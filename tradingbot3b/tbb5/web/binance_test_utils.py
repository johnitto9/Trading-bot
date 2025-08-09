import os
import sys
import sys
import os
print('[DEBUG] Script started (binance_test_utils.py)')
try:
    import logging
    print('[DEBUG] logging import OK')
    import asyncio
    print('[DEBUG] asyncio import OK')
except Exception as e:
    print(f'[ERROR] Exception during stdlib imports: {e}')
    sys.exit(1)

try:
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
    print('[DEBUG] sys.path adjusted')
except Exception as e:
    print(f'[ERROR] Exception adjusting sys.path: {e}')
    sys.exit(2)

try:
    from dotenv import load_dotenv
    load_dotenv()
    print('[DEBUG] dotenv loaded')
except Exception as e:
    print(f'[ERROR] Exception loading dotenv: {e}')
    sys.exit(3)

try:
    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    print(f"[DEBUG] BINANCE_API_KEY loaded: {bool(api_key)}, length: {len(api_key) if api_key else 0}")
    print(f"[DEBUG] BINANCE_API_SECRET loaded: {bool(api_secret)}, length: {len(api_secret) if api_secret else 0}")
except Exception as e:
    print(f'[ERROR] Exception reading env vars: {e}')
    sys.exit(4)

# --- TEST: comment out BinanceAdapter import for isolation ---
try:
    from core.exchange.adapters.binance_adapter import BinanceAdapter
    print('[DEBUG] BinanceAdapter import OK')
    from core.exchange.connection import ExchangeConnection
    print('[DEBUG] ExchangeConnection import OK')
except Exception as e:
    print(f'[ERROR] Exception importing BinanceAdapter/ExchangeConnection: {e}')
    sys.exit(5)

print('[DEBUG] End of early diagnostics. If you see this, all imports succeeded.')

# Uncomment below to re-enable the full test logic after confirming imports work.
# (If you want, I can do this automatically in the next step.)
# ---
# [Rest of the original test logic would go here]

logger = logging.getLogger("binance_test")

async def test_binance_credentials():
    try:
        connection = ExchangeConnection("binance")
        adapter = BinanceAdapter(connection)
        await adapter.initialize_client()
        # Test account info
        account_info = await adapter.client.get_account()
        logger.info(f"Account info: {account_info}")
        await adapter.close_client()
        return {"success": True, "account_info": account_info}
    except Exception as e:
        logger.error(f"Binance credentials test failed: {e}")
        return {"success": False, "error": str(e)}

async def test_binance_price_and_indicators():
    try:
        connection = ExchangeConnection("binance")
        adapter = BinanceAdapter(connection)
        await adapter.initialize_client()
        ticker = await adapter.client.get_symbol_ticker(symbol="BTCUSDT")
        price = float(ticker["price"])
        klines = await adapter.client.get_klines(symbol="BTCUSDT", interval="1m", limit=30)  # Use 30 for speed
        closes = [float(k[4]) for k in klines]
        ma10 = sum(closes[-10:]) / 10 if len(closes) >= 10 else None
        ma30 = sum(closes[-30:]) / 30 if len(closes) >= 30 else None
        # Simple RSI calculation
        deltas = [closes[i+1] - closes[i] for i in range(len(closes)-1)]
        gains = [d for d in deltas[-14:] if d > 0]
        losses = [-d for d in deltas[-14:] if d < 0]
        avg_gain = sum(gains) / 14 if gains else 0
        avg_loss = sum(losses) / 14 if losses else 1e-8
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        await adapter.close_client()
        logger.info(f"Price: {price}, MA10: {ma10}, MA30: {ma30}, RSI: {rsi}")
        return {"success": True, "price": price, "ma10": ma10, "ma30": ma30, "rsi": rsi}
    except Exception as e:
        logger.error(f"Binance price/indicators test failed: {e}")
        return {"success": False, "error": str(e)}

async def test_binance_all():
    results = {}
    results['credentials'] = await test_binance_credentials()
    results['price_indicators'] = await test_binance_price_and_indicators()
    return results

if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    loop = asyncio.get_event_loop()
    results = loop.run_until_complete(test_binance_all())
    print(results)
