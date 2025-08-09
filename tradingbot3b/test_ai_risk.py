import requests

url = "http://127.0.0.1:8000/api/heuristic-analysis"
payload = {
    "folders": ["C:/Users/jamor/Downloads/tradingbot3/data"],
    "incremental": True,
    "heuristic_only": True
}

try:
    resp = requests.post(url, json=payload, timeout=20)
    print(f"Status: {resp.status_code}")
    print(resp.json())
except Exception as e:
    print(f"Error: {e}")
