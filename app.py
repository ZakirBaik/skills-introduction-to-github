import os, requests
import yfinance as yf
import pandas as pd
from flask import Flask, request
from datetime import datetime

app = Flask(__name__)
TOKEN = os.environ["TELEGRAM_TOKEN"]

PAIRS = {
    "EUR/USD": ("EURUSD=X", 5),
    "GBP/USD": ("GBPUSD=X", 5),
    "USD/JPY": ("USDJPY=X", 3),
    "GOLD XAU/USD": ("GC=F", 2),
}

def get_rsi(close, period=14):
    delta = close.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = -delta.where(delta < 0, 0).rolling(period).mean()
    return 100 - (100 / (1 + gain/loss))

def analyze(name, ticker, dec):
    df = yf.download(ticker, period="3mo", interval="1d", progress=False, auto_adjust=True)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    close = df['Close']
    ema50 = close.ewm(span=50).mean().iloc[-1]
    rsi = get_rsi(close).iloc[-1]
    price = float(close.iloc[-1])
    sup = float(df.tail(20)['Low'].min())
    res = float(df.tail(20)['High'].max())
    atr = float((df['High']-df['Low']).tail(14).mean())
    if price > ema50 and rsi > 50:
        action, tp, sl = "🟢 BUY on Dip", price + atr*1.5, price - atr
    elif price < ema50 and rsi < 50:
        action, tp, sl = "🔴 SELL on Rally", price - atr*1.5, price + atr
    else:
        action, tp, sl = "🟡 WAIT", res, sup
    f = f"{{:.{dec}f}}"
    return f"{name} : {f.format(price)} | RSI {rsi:.1f} | {action}\nSup: {f.format(sup)} | Res: {f.format(res)}\nTP: {f.format(tp)} | SL: {f.format(sl)}\n"

def make_signal():
    msg = f"🤖 FOREX SIGNAL - {datetime.now().strftime('%d %b %Y %H:%M')}\n\n"
    for name, (ticker, dec) in PAIRS.items():
        try: msg += analyze(name, ticker, dec) + "\n"
        except Exception as e: msg += f"{name}: Error {e}\n"
    return msg + "Education only, not financial advice."

def send(chat_id, text):
    requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data={"chat_id": chat_id, "text": text})

@app.route("/", methods=["GET"])
def home():
    return "Bot is alive"

@app.route(f"/webhook/{TOKEN}", methods=["POST"])
def webhook():
    data = request.get_json()
    msg = data.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    text = (msg.get("text") or "").strip().lower()
    if not chat_id:
        return "ok"
    if text in ["/start", "/help"]:
        send(chat_id, "Hi! Type /signal for instant forex signal 📊")
    elif text.startswith("/signal"):
        send(chat_id, "⏳ Analyzing market, wait 10 sec...")
        send(chat_id, make_signal())
    else:
        send(chat_id, "Type /signal")
    return "ok"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
