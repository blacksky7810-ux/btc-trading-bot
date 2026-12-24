import json
import urllib.request
import urllib.error

BASE = "https://api1.tabdeal.org/fapi/v1"

endpoints = [
    ("PING", "/ping"),
    ("TIME", "/time"),
    ("EXCHANGE INFO", "/exchangeInfo"),
    ("ORDER BOOK", "/depth?symbol=BTCUSDT&limit=5"),
]

for name, path in endpoints:
    print(f"\n--- {name} ---")
    try:
        req = urllib.request.Request(
            BASE + path,
            headers={"User-Agent": "BTC-Paper-Bot/1.0"}
        )
        with urllib.request.urlopen(req, timeout=15) as response:
            data = response.read().decode("utf-8")
            print("HTTP:", response.status)
            print(data[:3000])
    except Exception as e:
        print("ERROR:", str(e))
