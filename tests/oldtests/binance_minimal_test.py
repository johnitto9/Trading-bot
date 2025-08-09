from dotenv import load_dotenv
import os

print("[DEBUG] Loading .env...")
load_dotenv()

api_key = os.getenv("BINANCE_API_KEY")
api_secret = os.getenv("BINANCE_API_SECRET")
print(f"[DEBUG] BINANCE_API_KEY: {bool(api_key)}, length: {len(api_key) if api_key else 0}")
print(f"[DEBUG] BINANCE_API_SECRET: {bool(api_secret)}, length: {len(api_secret) if api_secret else 0}")

try:
    from binance.client import Client
    print("[DEBUG] Binance Client import OK")
    client = Client(api_key, api_secret)
    print("[DEBUG] Client created, attempting get_account()...")
    account = client.get_account()
    print("[SUCCESS] Account info loaded:")
    print(account)
except Exception as e:
    print("[ERROR] Binance API call failed:", e)
