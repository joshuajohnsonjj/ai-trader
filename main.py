import schedule
import time
# from analyze_sentiment import fetch_tweets, analyze_sentiment
import trading_logic
import market_data
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import LimitOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from settings import TRADE_SIGNAL_THRESHOLD, LIQUIDATION_THRESHOLD, TRADING_SYMBOL, LIMIT_ORDER_BUFFER_SPREAD_FACTOR
from config import ALPACA_API_KEY, ALPACA_SECRET_KEY

trading_client = TradingClient(ALPACA_API_KEY, ALPACA_SECRET_KEY, paper=True)

def execute_trading_strategy():
    # Fetch sentiment data
    # tweets = fetch_tweets(keyword=TRADING_ASSET_NAME, count=10)
    # sentiment = analyze_sentiment(tweets)
    sentiment_score = 50 #sentiment.get("positive", 0) - sentiment.get("negative", 0)
    
    # Fetch price data
    price_data = market_data.fetch_price_and_indicator_data()

    # # Calculate signals
    result = trading_logic.calculate_signals(price_data, sentiment_score)

    # Check unrealized returns and safeguard
    position = trading_client.get_open_position(TRADING_SYMBOL)
    trade_acct = trading_client.get_account()
    
    # recent_pnl = trading_logic.get_recent_pnl(trading_client, position)
    # if recent_pnl <= LIQUIDATION_THRESHOLD * float(trade_acct.equity):
    #     print(f"Unrealized returns have dropped below -{(LIQUIDATION_THRESHOLD * 100):.2f}%. Liquidating all holdings!")
    #     best_bid, best_ask, spread = market_data.get_order_book()
    #     limit_buffer = trading_logic.calculate_dynamic_limit_buffer(
    #         spread,
    #         price_data['signal_data']['ATR'].iloc[-1]
    #     )
    #     limit_price = best_ask + limit_buffer
    #     limit_order_data = LimitOrderRequest(
    #         symbol=TRADING_SYMBOL,
    #         qty=position.qty,
    #         side=OrderSide.SELL,
    #         limit_price=limit_price,
    #         time_in_force=TimeInForce.IOC
    #     )

    #     trading_client.submit_order(order_data=limit_order_data)
    #     return

    did_execute_trade_on_signal = False
    
    # Trade based on signal and magnitude
    if result['magnitude'] >= TRADE_SIGNAL_THRESHOLD:

        qty = trading_logic.get_order_size(
            result['signal'],
            result['magnitude'],
            float(position.qty),
            price_data['signal_data']['ATR'].iloc[-1],
            float(trade_acct.buying_power),
            price_data['signal_data']['close'].iloc[-1]
        )

        best_bid, best_ask, spread = market_data.get_order_book()

        limit_buffer = trading_logic.calculate_dynamic_limit_buffer(
            spread,
            price_data['signal_data']['ATR'].iloc[-1]
        )
        print('limit_buffer ', limit_buffer)

        if result['signal'] == 'Buy':
            limit_price = best_bid - limit_buffer

            print(f"Strong Buy Signal (Magnitude: {result['magnitude']:.2f}).")
            print(f"Creating limit order to buy {qty:.5f} Bitcoin at worst price ${limit_price} USD for total order of {(limit_price * qty):.2f} USD...")

            limit_order_data = LimitOrderRequest(
                symbol=TRADING_SYMBOL,
                qty=qty,
                limit_price=limit_price,
                side=OrderSide.BUY,
                time_in_force=TimeInForce.IOC
            )

            # trading_client.submit_order(order_data=limit_order_data)
            did_execute_trade_on_signal = True

        elif result['signal'] == 'Sell':
            limit_price = best_ask + limit_buffer

            print(f"Strong Sell Signal (Magnitude: {result['magnitude']:.2f}).")
            print(f"Creating limit order to sell {qty:.5f} Bitcoin at worst price ${limit_price} USD for total order of ${(limit_price * qty):.2f} USD...")

            limit_order_data = LimitOrderRequest(
                symbol=TRADING_SYMBOL,
                qty=qty,
                limit_price=limit_price,
                side=OrderSide.SELL,
                time_in_force=TimeInForce.IOC
            )

            # trading_client.submit_order(order_data=limit_order_data)
            did_execute_trade_on_signal = True

        else:
            print('Hold signal recieved.')

    else:
        print(f"Holding position. Signal magnitude ({result['magnitude']:.2f}) below threshold ({TRADE_SIGNAL_THRESHOLD}).")

    if did_execute_trade_on_signal:
        print('Trade executed. Process complete.')
        return
    

    # Calculate take-profit level
    print('Checking take-profit level.')
    take_profit_price = trading_logic.calculate_take_profit_level(float(position.avg_entry_price), float(price_data['signal_data']['ATR'].iloc[-1]))
    if take_profit_price <= float(position.current_price):
        print(f'Average entry price of position: ', position.avg_entry_price)
        print(f'Current asset price: ', position.current_price)
        print(f"Take-profit level ({take_profit_price:.2f}) has been reached. executing sell order...")

        best_bid, best_ask, spread = market_data.get_order_book()
        limit_buffer = trading_logic.calculate_dynamic_limit_buffer(
            spread,
            price_data['signal_data']['ATR'].iloc[-1]
        )
        limit_price = best_ask + limit_buffer

        limit_order_data = LimitOrderRequest(
            symbol=TRADING_SYMBOL,
            qty=float(position.qty) * 0.25,
            side=OrderSide.SELL,
            limit_price=limit_price,
            time_in_force=TimeInForce.IOC
        )

        # trading_client.submit_order(order_data=limit_order_data)
        print('Take-profit trade executed. Process complete.')


# Schedule the bot to run every minute
# schedule.every(1).minute.do(execute_trading_strategy)

# while True:
#     schedule.run_pending()
#     time.sleep(1)

execute_trading_strategy()