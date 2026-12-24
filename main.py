
import json
import time
import urllib.request
import urllib.parse
from datetime import datetime, timezone

# BTC PAPER TRADING ASSISTANT
# SIGNAL ONLY - NO REAL ORDERS

SYMBOL = "BTCUSDT"
CAPITAL = 200.0
RISK_PERCENT = 0.0125
MAX_MARGIN = 100.0
LEVERAGE = 15
MAX_RISK = 3.0
POLL_SECONDS = 60
RUN_SECONDS = 7200

BASE_URL = "https://api.bybit.com"


def get_candles(interval, limit=100):
    params = urllib.parse.urlencode({
        "category": "linear",
        "symbol": SYMBOL,
        "interval": interval,
        "limit": limit
    })

    url = f"{BASE_URL}/v5/market/kline?{params}"
    req = urllib.request.Request(
        url, headers={"User-Agent": "BTC-Paper-Assistant"}
    )

    with urllib.request.urlopen(req, timeout=20) as response:
        data = json.loads(response.read())

    if data.get("retCode") != 0:
        raise Exception(data.get("retMsg", "Bybit API error"))

    candles = data["result"]["list"]
    candles.reverse()
    return candles


def ema(values, period):
    result = values[0]
    alpha = 2 / (period + 1)

    for value in values[1:]:
        result = alpha * value + (1 - alpha) * result

    return result


def calculate_rsi(values, period=14):
    changes = [
        values[i] - values[i - 1]
        for i in range(1, len(values))
    ]

    gains = [max(x, 0) for x in changes[-period:]]
    losses = [max(-x, 0) for x in changes[-period:]]

    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period

    if avg_loss == 0:
        return 100.0

    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def calculate_atr(candles, period=14):
    ranges = []

    for i in range(1, len(candles)):
        high = float(candles[i][2])
        low = float(candles[i][3])
        previous = float(candles[i - 1][4])

        ranges.append(max(
            high - low,
            abs(high - previous),
            abs(low - previous)
        ))

    return sum(ranges[-period:]) / period


def analyze_timeframe(interval):
    raw = get_candles(interval)

    # Exclude the currently forming candle
    candles = raw[:-1]

    closes = [float(c[4]) for c in candles]
    volumes = [float(c[5]) for c in candles]

    return {
        "price": closes[-1],
        "ema20": ema(closes[-60:], 20),
        "ema50": ema(closes[-60:], 50),
        "rsi": calculate_rsi(closes),
        "volume": volumes[-1],
        "avg_volume": sum(volumes[-21:-1]) / 20,
        "atr": calculate_atr(candles),
        "candle_time": candles[-1][0]
    }


def create_signal(fifteen, hourly):
    price = fifteen["price"]

    long_condition = (
        fifteen["ema20"] > fifteen["ema50"]
        and hourly["ema20"] > hourly["ema50"]
        and 50 < fifteen["rsi"] < 68
        and fifteen["volume"] > fifteen["avg_volume"]
    )

    short_condition = (
        fifteen["ema20"] < fifteen["ema50"]
        and hourly["ema20"] < hourly["ema50"]
        and 32 < fifteen["rsi"] < 50
        and fifteen["volume"] > fifteen["avg_volume"]
    )

    if long_condition:
        side = "LONG"
    elif short_condition:
        side = "SHORT"
    else:
        return None

    distance = fifteen["atr"] * 1.5

    if distance <= 0:
        return None

    risk_budget = min(CAPITAL * RISK_PERCENT, MAX_RISK)
    quantity = risk_budget / distance

    max_quantity = MAX_MARGIN * LEVERAGE / price
    quantity = min(quantity, max_quantity)

    actual_margin = quantity * price / LEVERAGE
    actual_risk = quantity * distance

    if side == "LONG":
        stop = price - distance
        target = price + distance * 2
    else:
        stop = price + distance
        target = price - distance * 2

    return {
        "side": side,
        "entry": price,
        "stop": stop,
        "target": target,
        "quantity": quantity,
        "margin": actual_margin,
        "risk": actual_risk,
        "rsi": fifteen["rsi"],
        "atr": fifteen["atr"]
    }


def display_signal(signal):
    print("\n" + "=" * 40)
    print("BTC PAPER TRADING SIGNAL")
    print("=" * 40)

    print("Time:", datetime.now(timezone.utc).isoformat())
    print("Direction:", signal["side"])
    print("Entry:", round(signal["entry"], 2))
    print("Stop Loss:", round(signal["stop"], 2))
    print("Take Profit:", round(signal["target"], 2))
    print("Quantity BTC:", round(signal["quantity"], 6))
    print("Margin:", round(signal["margin"], 2))
    print("Estimated Risk:", round(signal["risk"], 2))
    print("RSI:", round(signal["rsi"], 2))
    print("Reward/Risk: 2:1")
    print("MODE: PAPER ONLY")
    print("NO REAL ORDER PLACED")
    print("=" * 40)


def main():
    print("BTC PAPER ASSISTANT STARTED")
    print("Data source: Bybit")
    print("Market:", SYMBOL)
    print("Duration: 2 hours")
    print("Capital:", CAPITAL)
    print("Max risk:", MAX_RISK)

    start = time.monotonic()
    last_candle = None

    while time.monotonic() - start < RUN_SECONDS:
        try:
            fifteen = analyze_timeframe("15")
            hourly = analyze_timeframe("60")

            print("\nBTC:", round(fifteen["price"], 2))
            print("15m RSI:", round(fifteen["rsi"], 2))
            print(
                "1h trend:",
                "UP" if hourly["ema20"] > hourly["ema50"]
                else "DOWN"
            )

            if fifteen["candle_time"] != last_candle:
                last_candle = fifteen["candle_time"]
                signal = create_signal(fifteen, hourly)

                if signal:
                    display_signal(signal)
                else:
                    print("No confirmed signal.")

        except Exception as error:
            print("Market data error:", str(error))

        time.sleep(POLL_SECONDS)

    print("\nTWO-HOUR SESSION FINISHED.")


if __name__ == "__main__":
    main()
