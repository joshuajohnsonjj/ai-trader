import pandas as pd
import requests
import talib
from settings import TRADING_ASSET_NAME, TRADING_SYMBOL

def get_order_book():
    url = f"https://api.binance.us/api/v3/depth"
    response = requests.get(url, params={"symbol": TRADING_SYMBOL + 'T', "limit": 5})
    data = response.json()
    best_bid = float(data['bids'][0][0])  # Highest price buyers are offering
    best_ask = float(data['asks'][0][0])  # Lowest price sellers are asking
    spread = best_ask - best_bid  # Bid-ask spread
    return best_bid, best_ask, spread

def raw_price_data_to_dataframe(data):
     # Convert to DataFrame
    df = pd.DataFrame(data, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume', 'close_time',
                                        'base_asset_volume', 'number_of_trades', 'taker_buy_base_asset_volume',
                                        'taker_buy_quote_asset_volume', 'ignore'])
    df['close'] = df['close'].astype(float)
    df['base_asset_volume'] = df['base_asset_volume'].astype(float)
    df['open_time'] = pd.to_datetime(df['timestamp'], unit='ms')

    # Calculate RSI
    df['RSI'] = talib.RSI(df['close'], timeperiod=14)

    # Calculate Bollinger Bands
    df['UpperBand'], df['MiddleBand'], df['LowerBand'] = talib.BBANDS(
        df['close'],
        timeperiod=20,
        nbdevup=2,
        nbdevdn=2,
        matype=talib.MA_Type.SMA
    )

    # Average True Range - measure of volatility
    df['ATR'] = talib.ATR(df['high'], df['low'], df['close'], timeperiod=14)

    # Exponential Moving Averages
    df['EMA_12'] = talib.EMA(df['close'], timeperiod=12)
    df['EMA_26'] = talib.EMA(df['close'], timeperiod=26)

    # Calculate MACD
    df['MACD'], df['Signal'], _ = talib.MACD(df['close'], fastperiod=12, slowperiod=26, signalperiod=9)

    # Calculate Volume weighted average price
    df['TypicalPrice'] = (df['high'].astype(float) + df['low'].astype(float) + df['close'].astype(float)) / 3
    df['VWAP'] = (df['TypicalPrice'] * df['base_asset_volume']).sum() / df['base_asset_volume'].sum()

    return df[['open_time', 'close', 'base_asset_volume', 'RSI', 'UpperBand', 'MiddleBand', 'LowerBand', 'MACD', 'Signal', 'EMA_12', 'EMA_26', 'ATR', 'VWAP']]

def fetch_price_and_indicator_data():
    """Fetch recent price data and calculate indicators for a given symbol."""
    signal_url = f"https://api.binance.us/api/v3/klines?symbol={TRADING_SYMBOL + 'T'}&interval=1m&limit=120"
    confirmation_url = f"https://api.binance.us/api/v3/klines?symbol={TRADING_SYMBOL + 'T'}&interval=15m&limit=50"

    signal_data_response = requests.get(signal_url)
    confirmation_data_response = requests.get(confirmation_url)
    if signal_data_response.status_code != 200:
        raise Exception(f"Error fetching 1m interval data: {signal_data_response.status_code}, {signal_data_response.text}")
    if confirmation_data_response.status_code != 200:
        raise Exception(f"Error fetching 15 min interval data: {confirmation_data_response.status_code}, {confirmation_data_response.text}")
    
    signal_data = signal_data_response.json()
    confirmation_data = confirmation_data_response.json()

    return {
        "signal_data": raw_price_data_to_dataframe(signal_data),
        "confirmation_data": raw_price_data_to_dataframe(confirmation_data),
    }