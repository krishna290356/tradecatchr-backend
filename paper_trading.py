import json
import os


def get_file_name(user_id):

    return f"paper_trades_user_{user_id}.json"


def load_trades(user_id):

    file_name = get_file_name(user_id)

    if not os.path.exists(file_name):
        return []

    with open(file_name, "r") as file:

        try:
            return json.load(file)

        except:
            return []


def save_trades(user_id, trades):

    file_name = get_file_name(user_id)

    with open(file_name, "w") as file:
        json.dump(trades, file, indent=2)


def open_paper_trade(user_id, symbol, signal, entry, stop_loss, target):

    paper_trades = load_trades(user_id)

    trade = {
        "id": len(paper_trades) + 1,
        "symbol": symbol,
        "signal": signal,
        "entry": entry,
        "stop_loss": stop_loss,
        "target": target,
        "status": "OPEN",
        "exit_price": None,
        "pnl": None,
        "live_price": None,
        "live_pnl": None,
        "live_pnl_percent": None,
        "close_reason": None
    }

    paper_trades.append(trade)

    save_trades(user_id, paper_trades)

    return trade


def close_paper_trade(user_id, trade_id, exit_price):

    paper_trades = load_trades(user_id)

    for trade in paper_trades:

        if trade["id"] == trade_id:

            if trade["status"] == "CLOSED":
                return {"error": "Trade already closed"}

            trade["exit_price"] = exit_price
            trade["status"] = "CLOSED"

            if trade["signal"] == "BUY":
                trade["pnl"] = round(exit_price - trade["entry"], 2)

            elif trade["signal"] == "SELL":
                trade["pnl"] = round(trade["entry"] - exit_price, 2)

            trade["live_price"] = exit_price
            trade["live_pnl"] = trade["pnl"]
            trade["live_pnl_percent"] = round(
                (trade["pnl"] / trade["entry"]) * 100,
                2
            )

            save_trades(user_id, paper_trades)

            return trade

    return {"error": "Trade not found"}


def update_live_pnl(user_id, get_price_function):

    paper_trades = load_trades(user_id)

    for trade in paper_trades:

        if trade["status"] != "OPEN":
            continue

        current_price = get_price_function(trade["symbol"])

        if current_price is None:
            continue

        trade["live_price"] = current_price

        if trade["signal"] == "BUY":

            live_pnl = current_price - trade["entry"]

            if current_price >= trade["target"]:
                trade["status"] = "CLOSED"
                trade["exit_price"] = current_price
                trade["pnl"] = round(current_price - trade["entry"], 2)
                trade["close_reason"] = "TARGET HIT"

            elif current_price <= trade["stop_loss"]:
                trade["status"] = "CLOSED"
                trade["exit_price"] = current_price
                trade["pnl"] = round(current_price - trade["entry"], 2)
                trade["close_reason"] = "STOP LOSS HIT"

        elif trade["signal"] == "SELL":

            live_pnl = trade["entry"] - current_price

            if current_price <= trade["target"]:
                trade["status"] = "CLOSED"
                trade["exit_price"] = current_price
                trade["pnl"] = round(trade["entry"] - current_price, 2)
                trade["close_reason"] = "TARGET HIT"

            elif current_price >= trade["stop_loss"]:
                trade["status"] = "CLOSED"
                trade["exit_price"] = current_price
                trade["pnl"] = round(trade["entry"] - current_price, 2)
                trade["close_reason"] = "STOP LOSS HIT"

        else:
            live_pnl = 0

        trade["live_pnl"] = round(live_pnl, 2)
        trade["live_pnl_percent"] = round(
            (live_pnl / trade["entry"]) * 100,
            2
        )

    save_trades(user_id, paper_trades)

    return paper_trades


def get_all_paper_trades(user_id):

    paper_trades = load_trades(user_id)

    return {
        "total_trades": len(paper_trades),
        "trades": paper_trades
    }


def get_portfolio_summary(user_id):

    paper_trades = load_trades(user_id)

    total_trades = len(paper_trades)

    open_trades = [
        trade for trade in paper_trades
        if trade["status"] == "OPEN"
    ]

    closed_trades = [
        trade for trade in paper_trades
        if trade["status"] == "CLOSED"
    ]

    total_closed = len(closed_trades)

    total_pnl = sum(
        trade["pnl"] or 0
        for trade in closed_trades
    )

    live_pnl = sum(
        trade["live_pnl"] or 0
        for trade in open_trades
    )

    winning_trades = [
        trade for trade in closed_trades
        if trade["pnl"] is not None and trade["pnl"] > 0
    ]

    losing_trades = [
        trade for trade in closed_trades
        if trade["pnl"] is not None and trade["pnl"] < 0
    ]

    win_rate = (
        round((len(winning_trades) / total_closed) * 100, 2)
        if total_closed > 0
        else 0
    )

    best_trade = None
    worst_trade = None

    if closed_trades:
        best_trade = max(
            closed_trades,
            key=lambda trade: trade["pnl"] or 0
        )

        worst_trade = min(
            closed_trades,
            key=lambda trade: trade["pnl"] or 0
        )

    return {
        "total_trades": total_trades,
        "open_trades": len(open_trades),
        "closed_trades": total_closed,
        "wins": len(winning_trades),
        "losses": len(losing_trades),
        "win_rate": win_rate,
        "realized_pnl": round(total_pnl, 2),
        "live_pnl": round(live_pnl, 2),
        "total_pnl": round(total_pnl + live_pnl, 2),
        "best_trade": best_trade,
        "worst_trade": worst_trade
    }


def get_equity_curve(user_id):

    paper_trades = load_trades(user_id)

    equity = 0
    curve = []

    closed_trades = [
        trade for trade in paper_trades
        if trade["status"] == "CLOSED"
    ]

    for trade in closed_trades:

        pnl = trade["pnl"] or 0
        equity += pnl

        curve.append({
            "trade_id": trade["id"],
            "symbol": trade["symbol"],
            "pnl": pnl,
            "equity": round(equity, 2)
        })

    return {
        "total_points": len(curve),
        "equity_curve": curve
    }