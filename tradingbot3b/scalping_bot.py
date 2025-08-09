import ccxt
import pandas as pd
import numpy as np
from ta.momentum import RSIIndicator
from ta.trend import EMAIndicator, MACD
from ta.volatility import AverageTrueRange
import time
import os

# Configuración de la API de Binance Futuros (Reemplaza con tus claves)
BINANCE_API_KEY = os.getenv('BINANCE_API_KEY')
BINANCE_API_SECRET = os.getenv('BINANCE_API_SECRET')

if not BINANCE_API_KEY or not BINANCE_API_SECRET:
    raise EnvironmentError('BINANCE_API_KEY and BINANCE_API_SECRET environment variables must be set.')

exchange = ccxt.binance({
    'apiKey': BINANCE_API_KEY,
    'secret': BINANCE_API_SECRET,
    'enableRateLimit': True,
    'options': {
        'defaultType': 'future'  # Especifica que quieres operar con futuros
    }
})

# Función para obtener datos OHLCV
def fetch_data(symbol, timeframe, limit=100):
    print(f"Fetching data for {symbol} in {timeframe} timeframe.")
    ohlcv = exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
    df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    return df

# Función para calcular indicadores técnicos
def calculate_indicators(df, rsi_period=14):
    print("Calculating indicators.")
    df['ema_fast'] = EMAIndicator(df['close'], window=12).ema_indicator()
    df['ema_slow'] = EMAIndicator(df['close'], window=26).ema_indicator()
    macd = MACD(df['close'])
    df['macd'] = macd.macd()
    df['macd_signal'] = macd.macd_signal()
    df['rsi'] = RSIIndicator(df['close'], window=rsi_period).rsi()
    df['atr'] = AverageTrueRange(df['high'], df['low'], df['close'], window=14).average_true_range()
    return df

# Función para determinar la tendencia
def determine_trend(df):
    trend = 'bullish' if df['ema_fast'].iloc[-1] > df['ema_slow'].iloc[-1] else 'bearish'
    print(f"Determined trend: {trend}")
    return trend

# Función para colocar una orden
def place_order(symbol, side, amount, stop_loss, take_profit, leverage):
    print(f"Placing order: {side} {amount} {symbol} with SL: {stop_loss} and TP: {take_profit}")
    market = exchange.market(symbol)
    exchange.set_leverage(leverage, symbol)

    order_params = {"leverage": leverage}
    if side == 'buy':
        order = exchange.create_market_buy_order(symbol, amount, params=order_params)
        stop_loss_order = exchange.create_order(symbol, 'STOP_MARKET', 'sell', amount, stop_loss, params=order_params)
        take_profit_order = exchange.create_order(symbol, 'TAKE_PROFIT_MARKET', 'sell', amount, take_profit, params=order_params)
    else:
        order = exchange.create_market_sell_order(symbol, amount, params=order_params)
        stop_loss_order = exchange.create_order(symbol, 'STOP_MARKET', 'buy', amount, stop_loss, params=order_params)
        take_profit_order = exchange.create_order(symbol, 'TAKE_PROFIT_MARKET', 'buy', amount, take_profit, params=order_params)
    print(f"Order placed: {order}")
    return order, stop_loss_order, take_profit_order

# Estrategia de scalping
def scalping_strategy(symbol, amount, take_profit_percentage, stop_loss_percentage, risk_reward_ratio, timeframes=['1m', '5m', '15m'], rsi_period=14, rsi_oversold=30, rsi_overbought=70):
    print(f"Starting scalping strategy for {symbol}")
    # Obtener datos de múltiples temporalidades
    ohlcvs = {tf: fetch_data(symbol, tf) for tf in timeframes}

    # Analizar tendencias en cada temporalidad
    trends = {tf: determine_trend(calculate_indicators(df.copy())) for tf, df in ohlcvs.items()}

    for timeframe in timeframes:
        df = ohlcvs[timeframe]
        df = calculate_indicators(df.copy())

        last_price = df['close'].iloc[-1]
        last_rsi = df['rsi'].iloc[-1]
        last_macd = df['macd'].iloc[-1]
        last_macd_signal = df['macd_signal'].iloc[-1]
        last_atr = df['atr'].iloc[-1]

        trend = trends[timeframe]
        volume_threshold = df['volume'].mean() * 2
        confirm_macd = (last_macd > last_macd_signal if trend == 'bullish' else last_macd < last_macd_signal)
        confirm_volume = df['volume'].iloc[-1] > volume_threshold

        leverage = min(20, max(1, int(10 / last_atr)))

        stop_loss = last_price - (last_atr * stop_loss_percentage) if trend == 'bullish' else last_price + (last_atr * stop_loss_percentage)
        take_profit = last_price + (last_atr * risk_reward_ratio * stop_loss_percentage) if trend == 'bullish' else last_price - (last_atr * risk_reward_ratio * stop_loss_percentage)

        print(f"Timeframe: {timeframe}, Trend: {trend}, Last Price: {last_price}, RSI: {last_rsi}, MACD: {last_macd}, Volume: {df['volume'].iloc[-1]}")

        if trend == 'bullish':
            if last_price > df['high'].iloc[-2] and last_rsi < rsi_oversold and confirm_macd and confirm_volume:
                print("Conditions met for placing a buy order.")
                place_order(symbol, 'buy', amount, stop_loss, take_profit, leverage)
            else:
                print("Conditions not met for placing a buy order.")
        elif trend == 'bearish':
            if last_price < df['low'].iloc[-2] and last_rsi > rsi_overbought and confirm_macd and confirm_volume:
                print("Conditions met for placing a sell order.")
                place_order(symbol, 'sell', amount, stop_loss, take_profit, leverage)
            else:
                print("Conditions not met for placing a sell order.")

# Parámetros de ejemplo (ajusta según tus preferencias)
symbol = 'BTC/USDT'
amount = 0.00042857  # Aproximadamente 30 USDT con el precio de BTC a 70,000 USDT
take_profit_percentage = 0.01
stop_loss_percentage = 0.005
risk_reward_ratio = 2

while True:
    try:
        scalping_strategy(symbol, amount, take_profit_percentage, stop_loss_percentage, risk_reward_ratio)
    except Exception as e:
        print(f"Error: {e}")
    time.sleep(60)