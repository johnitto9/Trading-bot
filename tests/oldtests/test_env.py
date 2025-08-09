from dotenv import load_dotenv
import os

print("[DEBUG] Script started")
load_dotenv()
print("[DEBUG] .env loaded")

api_key = os.getenv("BINANCE_API_KEY")
api_secret = os.getenv("BINANCE_API_SECRET")
print(f"[DEBUG] BINANCE_API_KEY loaded: {bool(api_key)}, length: {len(api_key) if api_key else 0}")
print(f"[DEBUG] BINANCE_API_SECRET loaded: {bool(api_secret)}, length: {len(api_secret) if api_secret else 0}")

try:
    import sys
    print(f"[DEBUG] Python version: {sys.version}")
    import platform
    print(f"[DEBUG] Platform: {platform.platform()}")
except Exception as e:
    print(f"[ERROR] Exception during sys/platform info: {e}")

# Try importing binance adapter, but catch errors
try:
    from core.exchange.adapters.binance_adapter import BinanceAdapter
    print("[DEBUG] BinanceAdapter import OK")
except Exception as e:
    print(f"[ERROR] Exception importing BinanceAdapter: {e}")

print("[DEBUG] End of test_env.py")
