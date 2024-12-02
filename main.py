import schedule
import time
# from analyze_sentiment import fetch_tweets, analyze_sentiment
from trading_logic import fetch_price_data, calculate_signals
from alpaca.trading.client import TradingClient
from settings import TRADE_SIGNAL_THRESHOLD, LIQUIDATION_THRESHOLD, TRADING_SYMBOL
from config import ALPACA_API_KEY, ALPACA_SECRET_KEY
import pandas as pd

trading_client = TradingClient(ALPACA_API_KEY, ALPACA_SECRET_KEY)

# TODO cache gains value in memory potentially so we dont have to request this everytime
def get_recent_pnl():
    """Calculate unrealized returns and realized gains for BTC/USD over the past 30 days."""

    # Fetch unrealized returns for BTC/USD position
    unrealized_returns = 0
    positions = trading_client.get_open_position()
    for position in positions:
        if position.symbol == TRADING_SYMBOL:
            unrealized_returns += float(position.unrealized_pl)

    # Fetch realized gains for BTC/USD over the past 30 days
    realized_gains = 0
    orders = trading_client.get_orders(side=TradingClient.OrderSide.SELL, status=TradingClient.QueryOrderStatus.CLOSED, symbols=[TRADING_SYMBOL], after=(pd.Timestamp.now() - pd.Timedelta(days=30)).isoformat())
    for order in orders:
        realized_gains += float(order.filled_qty) * float(order.filled_avg_price)

    total_returns = unrealized_returns + realized_gains
    print(f"Unrealized Returns: {unrealized_returns}, Realized Gains (30 days): {realized_gains}, Total Returns: {total_returns}")
    return total_returns

def execute_trading_strategy():
    # Fetch sentiment data
    # tweets = fetch_tweets(keyword=TRADING_ASSET_NAME, count=10)
    # sentiment = analyze_sentiment(tweets)
    sentiment_score = 80 #sentiment.get("positive", 0) - sentiment.get("negative", 0)
    
    # Fetch price data
    price_data = fetch_price_data(TRADING_SYMBOL)
    
    # Calculate signals
    signals = calculate_signals(price_data, sentiment_score)
    latest_signal = signals.iloc[-1]['Signal']
    magnitude = signals.iloc[-1]['Magnitude']

    print(latest_signal, magnitude)
    return
    
    # Check unrealized returns and safeguard
    recent_pnl = get_recent_pnl()
    if recent_pnl <= LIQUIDATION_THRESHOLD * float(alpaca.get_account().equity):
        print("Unrealized returns have dropped below -25%. Liquidating all holdings!")
        positions = alpaca.list_positions()
        # TODO probable dont need to list positions to do this
        for position in positions:
            if position.symbol == TRADING_SYMBOL:
                alpaca.submit_order(
                    symbol=TRADING_SYMBOL,
                    qty=position.qty,
                    side="sell",
                    type="market",
                    time_in_force="gtc"
                )
        return
    
    # Trade based on signal and magnitude
    if magnitude >= TRADE_SIGNAL_THRESHOLD:
        if latest_signal == 'Buy':
            print(f"Strong Buy Signal (Magnitude: {magnitude:.2f}). Buying Bitcoin...")
            qty = magnitude * 0.001  # Adjust for magnitude
            alpaca.submit_order(
                symbol=TRADING_SYMBOL,
                qty=qty,
                side="buy",
                type="market",
                time_in_force="gtc"
            )
        elif latest_signal == 'Sell':
            print(f"Strong Sell Signal (Magnitude: {magnitude:.2f}). Selling Bitcoin...")
            qty = magnitude * 0.001
            alpaca.submit_order(
                symbol=TRADING_SYMBOL,
                qty=qty,
                side="sell",
                type="market",
                time_in_force="gtc"
            )
    else:
        print(f"Holding position. Signal magnitude ({magnitude:.2f}) below threshold ({TRADE_SIGNAL_THRESHOLD}).")


# Schedule the bot to run every minute
# schedule.every(1).minute.do(execute_trading_strategy)

# while True:
#     schedule.run_pending()
#     time.sleep(1)

execute_trading_strategy()