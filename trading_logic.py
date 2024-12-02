import numpy as np
import pandas as pd
from alpaca.data.historical import CryptoHistoricalDataClient
from alpaca.data.requests import CryptoBarsRequest
from alpaca.data.timeframe import TimeFrame
from datetime import datetime, timedelta
from config import OPENAI_API_KEY
from settings import TRADING_ASSET_NAME, TRADING_SYMBOL
import openai

openai.api_key = OPENAI_API_KEY
crypto_client = CryptoHistoricalDataClient()

def fetch_price_data(symbol, timeframe=TimeFrame.Minute, limit=100):
    """Fetch recent price data for a given symbol."""
    request_params = CryptoBarsRequest(
        symbol_or_symbols=[symbol],
        timeframe=timeframe,
        start=datetime.now() - timedelta(hours=12),
        end=datetime.now()
    )
    barset = crypto_client.get_crypto_bars(request_params).df

    print(barset)
    return barset[TRADING_SYMBOL]

def calculate_indicators(price_data):
    """Calculate RSI and Bollinger Bands."""
    # RSI
    delta = price_data['close'].diff(1)
    gain = np.where(delta > 0, delta, 0)
    loss = np.where(delta < 0, abs(delta), 0)
    avg_gain = pd.Series(gain).rolling(window=14).mean()
    avg_loss = pd.Series(loss).rolling(window=14).mean()
    rs = avg_gain / avg_loss
    price_data['RSI'] = 100 - (100 / (1 + rs))
    
    # Bollinger Bands
    price_data['SMA20'] = price_data['close'].rolling(window=20).mean()
    price_data['StdDev'] = price_data['close'].rolling(window=20).std()
    price_data['UpperBand'] = price_data['SMA20'] + (price_data['StdDev'] * 2)
    price_data['LowerBand'] = price_data['SMA20'] - (price_data['StdDev'] * 2)
    return price_data

def openai_predict_movement(data, sentiment_score):
    """Ask OpenAI to predict movement based on indicators and sentiment."""
    prompt = f"""
    Given the following data on {TRADING_ASSET_NAME} trading:
    - RSI: {data['RSI'][-1]:.2f}
    - Bollinger Bands: Upper = {data['UpperBand'][-1]:.2f}, Lower = {data['LowerBand'][-1]:.2f}, Current Price = {data['close'][-1]:.2f}
    - Sentiment Score: {sentiment_score:.2f} (out of 0-100 where 0 is most bearish and 100 is most bullish)
    
    Predict whether the price will rise or fall over the next 24 hours, the strength of this movement, and whether it is a good time to buy or sell. Provide your answer as JSON:
    {{
        "signal": "Buy/Sell",
        "magnitude": 0.0 (strength of signal between 0 and 1, where 1 indicates buy as much as possible/sell everything and 0 indicates hold)
    }}
    """
    response = openai.Completion.create(
        engine="text-davinci-003",
        prompt=prompt,
        max_tokens=100
    )
    return eval(response['choices'][0]['text'])

def calculate_signals(price_data, sentiment_score):
    """Generate trading signals based on indicators, sentiment, and AI predictions."""
    price_data = calculate_indicators(price_data)
    
    # Get OpenAI prediction
    prediction = openai_predict_movement(price_data, sentiment_score)
    signal = prediction.get("signal", "Hold")
    magnitude = prediction.get("magnitude", 0)
    
    price_data['Signal'] = signal
    price_data['Magnitude'] = magnitude
    return price_data
