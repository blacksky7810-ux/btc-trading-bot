
import json
import time
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

# BTC Paper Trading Assistant
# Simulation only - NO REAL ORDERS

SYMBOL = "BTCUSDT"
INTERVAL = "15m"
CAPITAL = 200.0
RISK_PERCENT = 0.0125
MAX_POSITIONS = 2
MAX_MARGIN_PER_POSITION = 100.0
LEVERAGE = 15
ATR_MULTIPLIER = 1.5
REWARD_RISK = 2.0
CHECK_SECONDS = 60

STATE_FILE = Path("paper_state.json")


def get_candles(interval, limit=200):
    url = (
        "https://fapi.binance.com/fapi/v1/klines"
        f"?symbol={SYMBOL}&interval={interval}&limit={limit}"
    )
    request = urllib.request.Request(
        url, headers={"User-Agent": "BTC-Paper-Bot"}
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read())


def ema(values, period):
    result = values[0]
    multiplier = 2 / (period + 1)
    for value in values[1:]:
        result = value * multiplier + result * (1 - multiplier)
    return result


def rsi(values, period=14):
    changes = [values[i] - values[i-1]
               for i in range(1, len(values))]
    gains = [max(x, 0) for x in changes[-period:]]
    losses = [max(-x, 0) for x in changes[-period:]]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def atr(candles, period=14):
    ranges = []
    for i in range(1, len(candles)):
        high = float(candles[i][2])
        low = float(candles[i][3])
        previous = float(candles[i-1][4])
        ranges.append(max(
            high - low,
            abs(high - previous),
            abs(low - previous)
        ))
    return sum(ranges[-period:]) / period


def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {
        "equity": CAPITAL,
        "positions": [],
        "last_signal_candle": None
    }


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2))


def analyze():
    candles = get_candles(INTERVAL)
    closed = candles[:-1]

    closes = [float(c[4]) for c in closed]
    fast = ema(closes[-100:], 20)
    slow = ema(closes[-100:], 50)
    momentum = rsi(closes)
    volatility = atr(closed)

    last = closed[-1]
    entry = float(last[4])

    if fast > slow and 50 < momentum < 70:
        side = "LONG"
    elif fast < slow and 30 < momentum < 50:
        side = "SHORT"
    else:
        side = None

    return {
        "side": side,
        "entry": entry,
        "atr": volatility,
        "rsi": momentum,
        "ema20": fast,
        "ema50": slow,
        "candle_time": last[0]
    }


def open_paper_position(state, signal):
    side = signal["side"]
    entry = signal["entry"]
    distance = signal["atr"] * ATR_MULTIPLIER

    if side == "LONG":
        stop = entry - distance
        target = entry + distance * REWARD_RISK
    else:
        stop = entry + distance
        target = entry - distance * REWARD_RISK

    risk_budget = state["equity"] * RISK_PERCENT
    quantity = risk_budget / distance

    max_quantity = (
        MAX_MARGIN_PER_POSITION * LEVERAGE / entry
    )
    quantity = min(quantity, max_quantity)

    margin = quantity * entry / LEVERAGE
    actual_risk = quantity * distance

    if margin > MAX_MARGIN_PER_POSITION:
        print("Margin limit exceeded.")
        return

    if sum(p["margin"] for p in state["positions"]) + margin > CAPITAL:
        print("Insufficient paper margin.")
        return

    position = {
        "side": side,
        "entry": entry,
        "stop": stop,
        "target": target,
        "quantity": quantity,
        "margin": margin,
        "risk": actual_risk
    }

    print("\nPROPOSED PAPER TRADE")
    print("Side:", side)
    print("Entry:", round(entry, 2))
    print("Stop:", round(stop, 2))
    print("Target:", round(target, 2))
    print("Margin:", round(margin, 2))
    print("Estimated loss at stop:", round(actual_risk, 2))

    approval = input("Approve paper entry? (yes/no): ").strip().lower()

    if approval == "yes":
        state["positions"].append(position)
        save_state(state)
        print("Paper position opened.")
    else:
        print("Trade rejected.")


def manage_positions(state):
    if not state["positions"]:
        return

    candles = get_candles("1m", 3)
    candle = candles[-2]

    high = float(candle[2])
    low = float(candle[3])

    remaining = []

    for p in state["positions"]:
        exit_price = None
        reason = None

        if p["side"] == "LONG":
            if low <= p["stop"]:
                exit_price = p["stop"]
                reason = "STOP LOSS"
            elif high >= p["target"]:
                exit_price = p["target"]
                reason = "TAKE PROFIT"
        else:
            if high >= p["stop"]:
                exit_price = p["stop"]
                reason = "STOP LOSS"
            elif low <= p["target"]:
                exit_price = p["target"]
                reason = "TAKE PROFIT"

        if exit_price is None:
            remaining.append(p)
            continue

        direction = 1 if p["side"] == "LONG" else -1
        pnl = (
            (exit_price - p["entry"])
            * p["quantity"] * direction
        )

        state["equity"] += pnl

        print("\nPOSITION CLOSED:", reason)
        print("Exit:", round(exit_price, 2))
        print("Paper PnL:", round(pnl, 2))
        print("Paper equity:", round(state["equity"], 2))

    state["positions"] = remaining
    save_state(state)


def main():
    print("BTC PAPER TRADING ASSISTANT")
    print("Simulation mode only.")
    print("Starting equity:", CAPITAL)

    state = load_state()

    while True:
        try:
            manage_positions(state)

            signal = analyze()

            print("\nTime:", datetime.now(timezone.utc))
            print("BTC:", signal["entry"])
            print("RSI:", round(signal["rsi"], 2))
            print("EMA20:", round(signal["ema20"], 2))
            print("EMA50:", round(signal["ema50"], 2))
            print("Signal:", signal["side"] or "NO TRADE")
            print("Open positions:", len(state["positions"]))

            if (
                signal["side"]
                and len(state["positions"]) < MAX_POSITIONS
                and signal["candle_time"] != state["last_signal_candle"]
            ):
                state["last_signal_candle"] = signal["candle_time"]
                save_state(state)
                open_paper_position(state, signal)

            time.sleep(CHECK_SECONDS)

        except KeyboardInterrupt:
            print("Bot stopped.")
            break
        except Exception as error:
            print("Error:", error)
            time.sleep(CHECK_SECONDS)


if __name__ == "__main__":
    main()

