import pandas as pd
from config import OPENAI_API_KEY
from settings import TRADING_ASSET_NAME, TRADING_SYMBOL, LIMIT_ORDER_BUFFER_SPREAD_FACTOR
from openai import OpenAI


aiclient = OpenAI(api_key=OPENAI_API_KEY)

'''
TODO:
    Analytics Dashboard:
Build a dashboard to track:
Cumulative profit/loss.
Win/loss ratio and average trade duration.
Key performance metrics (Sharpe ratio, max drawdown, etc.).
Trade Logging:
Maintain detailed logs for each trade (signal, magnitude, execution price, etc.) for analysis and debugging.
'''

def calculate_signals(data, sentiment_score):
    """Ask OpenAI to predict movement based on indicators and sentiment."""

    prompt = f"""
    I am going to provide recent trading data, indicators, and sentiment data for {TRADING_ASSET_NAME}. I will provide you with
    data based on 1m and 15m intervals. Use the 1m interval data to form an initial conclusion and then use the 15m interval data 
    to confirm your prediction. You should determine if each metric indicates buy/sell based on the 1m interval data, then see 
    what percentage of the metrics agree, then compare with the 15m interval data. Using this logic produce a buy/sell/hold signal 
    based on whether we believe the price will move up or down over the next 24 hours, and calculate a strength/confidence rating.
    
    Here is the 1m interval data (values represent mean of latest 3 intervals):
        - RSI: {data['signal_data']['RSI'].iloc[-3:].mean():.2f}
        - ATR: {data['signal_data']['ATR'].iloc[-3:].mean():.2f}
        - Bollinger Bands:
            - Upper Band: {data['signal_data']['UpperBand'].iloc[-3:].mean():.2f}
            - Middle Band: {data['signal_data']['MiddleBand'].iloc[-3:].mean():.2f}
            - Lower Band: {data['signal_data']['LowerBand'].iloc[-3:].mean():.2f}
            - Current Price: {data['signal_data']['close'].iloc[-3:].mean():.2f}
        - MACD:
            - MACD Line: {data['signal_data']['MACD'].iloc[-3:].mean():.2f}
            - Signal Line: {data['signal_data']['Signal'].iloc[-3:].mean():.2f}
        - EMA:
            - EMA 12: {data['signal_data']['EMA_12'].iloc[-3:].mean():.2f}
            - EMA 26: {data['signal_data']['EMA_26'].iloc[-3:].mean():.2f}
        - VWAP: {data['signal_data']['VWAP'].iloc[-3:].mean():.2f}
        - Volume: {data['signal_data']['base_asset_volume'].iloc[-3:].mean():.2f} (In {TRADING_ASSET_NAME})
        - Sentiment Score: {sentiment_score:.2f} (out of 0-100 where 0 is most bearish and 100 is most bullish)

    Here is the 15m interval data (values represent mean of latest 3 intervals):
        - RSI: {data['confirmation_data']['RSI'].iloc[-3:].mean():.2f}
        - ATR: {data['confirmation_data']['ATR'].iloc[-3:].mean():.2f}
        - Bollinger Bands:
            - Upper Band: {data['confirmation_data']['UpperBand'].iloc[-3:].mean():.2f}
            - Middle Band: {data['confirmation_data']['MiddleBand'].iloc[-3:].mean():.2f}
            - Lower Band: {data['confirmation_data']['LowerBand'].iloc[-3:].mean():.2f}
            - Current Price: {data['confirmation_data']['close'].iloc[-3:].mean():.2f}
        - MACD:
            - MACD Line: {data['confirmation_data']['MACD'].iloc[-3:].mean():.2f}
            - Signal Line: {data['confirmation_data']['Signal'].iloc[-3:].mean():.2f}
        - EMA:
            - EMA 12: {data['confirmation_data']['EMA_12'].iloc[-3:].mean():.2f}
            - EMA 26: {data['confirmation_data']['EMA_26'].iloc[-3:].mean():.2f}
        - VWAP: {data['confirmation_data']['VWAP'].iloc[-3:].mean():.2f}
        - Volume: {data['confirmation_data']['base_asset_volume'].iloc[-3:].mean():.2f} (In {TRADING_ASSET_NAME})
        - Sentiment Score: {sentiment_score:.2f} (out of 0-100 where 0 is most bearish and 100 is most bullish)

    Provide your answer in the following JSON format with the JSON string only and no other text including without markdown i.e. ```json:
    {{
        "signal": "Buy/Sell/Hold",
        "magnitude": 0.0 (strength of signal between 0 and 1, where 1 indicates the strongest signal and 0 indicates no action)
    }}
    """

    completion = aiclient.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "user", "content": prompt}
        ]
    )


    return eval(completion.choices[0].message.content)


# TODO optimize realized gains calculation
def get_recent_pnl(trading_client, position):
    """Calculate unrealized returns and realized gains for BTC/USD over the past 30 days."""

    # Fetch unrealized returns for BTC/USD position
    unrealized_returns = float(position.unrealized_pl)

    # Fetch realized gains for BTC/USD over the past 30 days
    realized_gains = 0
    orders = trading_client.get_orders(
        side=trading_client.TradingClient.OrderSide.SELL,
        status=trading_client.TradingClient.QueryOrderStatus.CLOSED,
        symbols=[TRADING_SYMBOL],
        after=(pd.Timestamp.now() - pd.Timedelta(days=30)).isoformat()
    )
    for order in orders:
        realized_gains += float(order.filled_qty) * float(order.filled_avg_price)

    total_returns = unrealized_returns + realized_gains

    print(f"Unrealized Returns: {unrealized_returns}, Realized Gains (30 days): {realized_gains}, Total Returns: {total_returns}")

    return total_returns

def get_order_size(action, signal_magnitude, current_position, atr, buying_power, current_price, atr_multiplier=1.5):
    """Dynamically determines size of order to be placed based on available buying power, signal strength, and volitality."""

    if action == "Buy":
        # Adjust allocation based on ATR
        atr_adjusted_allocation = buying_power / (atr * atr_multiplier)

        # Cap the position size by buying power and signal magnitude
        max_position_by_cash = buying_power / current_price
        dynamic_position_size = atr_adjusted_allocation * signal_magnitude

        # Final position size (cannot exceed max affordable position)
        position_size = min(dynamic_position_size, max_position_by_cash)

        return max(position_size, 0)  # Ensure non-negative quantity

    elif action == "Sell":
        # Calculate target sell quantity (scaled by magnitude)
        sell_quantity = current_position * signal_magnitude
        return max(sell_quantity, 0)  # Ensure non-negative quantity

    else:
        return 0
    
def calculate_take_profit_level(avg_entry_price, atr, atr_multiplier=1.5, risk_to_reward_ratio=10):
    """
    Calculate dynamic take-profit levels using ATR.

    :param entry_price: Trade entry price in USD.
    :param atr: Average True Range (volatility indicator).
    :param atr_multiplier: Multiplier for ATR to calculate stop-loss distance.
    :param risk_to_reward_ratio: Ratio of reward to risk (e.g., 2 for 1:2 ratio).
    :return: stop_loss_price, take_profit_price
    """
    # Calculate stop-loss distance
    stop_loss_distance = atr * atr_multiplier

    # Calculate take-profit distance
    take_profit_distance = stop_loss_distance * risk_to_reward_ratio

    # Calculate take-profit price
    take_profit_price = avg_entry_price + take_profit_distance

    return take_profit_price

def calculate_dynamic_limit_buffer(spread, atr):
    # Use a weighted combination of ATR and spread
    buffer_from_spread = spread * LIMIT_ORDER_BUFFER_SPREAD_FACTOR
    buffer_from_atr = atr * 0.2  # 20% of ATR

    # Choose the larger of the two buffers
    dynamic_buffer = max(buffer_from_spread, buffer_from_atr)
    
    # Ensure it's meaningful
    dynamic_buffer = max(dynamic_buffer, 0.1)  # Ensure no buffer is too small
    return dynamic_buffer