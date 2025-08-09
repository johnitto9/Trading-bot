import os
import requests
from dotenv import load_dotenv

load_dotenv()

HYPERBOLIC_ENDPOINT = os.environ.get("HYPERBOLIC_ENDPOINT", "https://api.hyperbolic.xyz/v1/chat/completions")
HYPERBOLIC_TOKEN = os.environ.get("HYPERBOLIC_TOKEN", "YOUR_HYPERBOLIC_TOKEN")

print("Token loaded:", HYPERBOLIC_TOKEN)

headers = {
    "Authorization": f"Bearer {HYPERBOLIC_TOKEN.strip()}",
    "Content-Type": "application/json"
}

payload = {
    "model": "meta-llama/Meta-Llama-3.1-70B-Instruct",
    "messages": [
        {"role": "system", "content": "You are an expert trading risk analyst AI."},
        {"role": "user", "content": "Analyze the following market data and provide a risk assessment:\nBTC price: 103100, RSI: 58.2, MA50: 66900, MA200: 62200, trend: up"}
    ],
    "temperature": 0.2
}

response = requests.post(HYPERBOLIC_ENDPOINT, json=payload, headers=headers)
print("Status:", response.status_code)
print(response.json())
