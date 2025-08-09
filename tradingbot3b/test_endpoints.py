import requests

endpoints = [
    ("BTC Price", "http://127.0.0.1:8000/api/price/btc"),
    ("News", "http://127.0.0.1:8000/api/news"),
    ("Backtests", "http://127.0.0.1:8000/api/backtests"),
    ("Paper Trading Status", "http://127.0.0.1:8000/api/paper/status"),
    ("Live Trading Status", "http://127.0.0.1:8000/api/live/status"),
]

for name, url in endpoints:
    print(f"\n=== {name} ===")
    try:
        resp = requests.get(url, timeout=10)
        print(f"Status: {resp.status_code}")
        try:
            print(resp.json())
        except Exception:
            print(resp.text)
    except Exception as e:
        print(f"Error: {e}")
