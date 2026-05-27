def run_backtest(df):

    trades = []

    position = None

    total_profit = 0

    gross_profit = 0

    gross_loss = 0

    max_drawdown = 0

    current_drawdown = 0

    for i in range(30, len(df)):

        row = df.iloc[i]

        # BUY condition
        buy_condition = (

            row["EMA9"] > row["EMA21"]

            and row["RSI"] > 55

            and row["Volume"] > row["Volume_Avg"] * 1.3

            and row["Close"] > row["VWAP"]

            and row["MACD"] > row["MACD_SIGNAL"]

        )

        # SELL condition
        sell_condition = (

            row["EMA9"] < row["EMA21"]

            and row["RSI"] < 45

            and row["Close"] < row["VWAP"]

            and row["MACD"] < row["MACD_SIGNAL"]

        )

        # BUY ENTRY
        if buy_condition and position is None:

            position = {
                "type": "BUY",
                "entry": float(row["Close"])
            }

        # SELL ENTRY
        elif sell_condition and position is None:

            position = {
                "type": "SELL",
                "entry": float(row["Close"])
            }

        # TRADE MANAGEMENT
        if position:

            current = float(row["Close"])

            # BUY TRADE
            if position["type"] == "BUY":

                entry = position["entry"]

                # WIN
                if current >= entry * 1.02:

                    profit = 2

                    trades.append(profit)

                    total_profit += profit

                    gross_profit += profit

                    current_drawdown = 0

                    position = None

                # LOSS
                elif current <= entry * 0.99:

                    loss = -1

                    trades.append(loss)

                    total_profit += loss

                    gross_loss += abs(loss)

                    current_drawdown += abs(loss)

                    max_drawdown = max(
                        max_drawdown,
                        current_drawdown
                    )

                    position = None

            # SELL TRADE
            elif position["type"] == "SELL":

                entry = position["entry"]

                # WIN
                if current <= entry * 0.98:

                    profit = 2

                    trades.append(profit)

                    total_profit += profit

                    gross_profit += profit

                    current_drawdown = 0

                    position = None

                # LOSS
                elif current >= entry * 1.01:

                    loss = -1

                    trades.append(loss)

                    total_profit += loss

                    gross_loss += abs(loss)

                    current_drawdown += abs(loss)

                    max_drawdown = max(
                        max_drawdown,
                        current_drawdown
                    )

                    position = None

    total_trades = len(trades)

    wins = len([x for x in trades if x > 0])

    losses = len([x for x in trades if x < 0])

    win_rate = (
        round((wins / total_trades) * 100, 2)
        if total_trades > 0
        else 0
    )

    average_win = (
        round(gross_profit / wins, 2)
        if wins > 0
        else 0
    )

    average_loss = (
        round(gross_loss / losses, 2)
        if losses > 0
        else 0
    )

    # PROFIT FACTOR
    if gross_loss > 0:
        profit_factor = round(gross_profit / gross_loss, 2)
    else:
        profit_factor = 999 if gross_profit > 0 else 0

    net_return = round(total_profit, 2)

    # STRATEGY QUALITY
    strategy_quality = "WEAK"

    if total_trades < 10:
        strategy_quality = "LOW_SAMPLE"

    elif profit_factor >= 1.5 and win_rate >= 50:
        strategy_quality = "STRONG"

    elif profit_factor >= 1:
        strategy_quality = "MODERATE"

    return {

        "total_trades": total_trades,

        "wins": wins,

        "losses": losses,

        "win_rate": win_rate,

        "profit_factor": profit_factor,

        "average_win": average_win,

        "average_loss": average_loss,

        "net_return": net_return,

        "max_drawdown": max_drawdown,

        "strategy_quality": strategy_quality
    }