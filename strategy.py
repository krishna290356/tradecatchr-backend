def add_indicators(df):
    df = df.copy()

    # EMA
    df["EMA9"] = df["Close"].ewm(span=9, adjust=False).mean()
    df["EMA21"] = df["Close"].ewm(span=21, adjust=False).mean()

    # RSI
    delta = df["Close"].diff()

    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)

    avg_gain = gain.rolling(14).mean()
    avg_loss = loss.rolling(14).mean()

    rs = avg_gain / avg_loss

    df["RSI"] = 100 - (100 / (1 + rs))

    # Volume average
    df["Volume_Avg"] = df["Volume"].rolling(20).mean()

    # VWAP
    typical_price = (
        df["High"] +
        df["Low"] +
        df["Close"]
    ) / 3

    df["VWAP"] = (
        typical_price * df["Volume"]
    ).cumsum() / df["Volume"].cumsum()

    # MACD
    ema12 = df["Close"].ewm(span=12, adjust=False).mean()
    ema26 = df["Close"].ewm(span=26, adjust=False).mean()

    df["MACD"] = ema12 - ema26

    df["MACD_SIGNAL"] = (
        df["MACD"]
        .ewm(span=9, adjust=False)
        .mean()
    )

    return df


def generate_signal(df):
    latest = df.iloc[-1]

    signal = "AVOID"

    reason = []

    # Bullish analysis
    if latest["EMA9"] > latest["EMA21"]:
        reason.append("EMA trend is bullish")

    if latest["RSI"] > 55:
        reason.append("RSI shows bullish momentum")

    if latest["Volume"] > latest["Volume_Avg"] * 1.3:
        reason.append("Volume is stronger than average")

    if latest["Close"] > latest["VWAP"]:
        reason.append("Price is above VWAP")

    if latest["MACD"] > latest["MACD_SIGNAL"]:
        reason.append("MACD bullish crossover")

    # Bearish analysis
    if latest["EMA9"] < latest["EMA21"]:
        reason.append("EMA trend is bearish")

    if latest["RSI"] < 45:
        reason.append("RSI shows bearish momentum")

    if latest["Close"] < latest["VWAP"]:
        reason.append("Price is below VWAP")

    if latest["MACD"] < latest["MACD_SIGNAL"]:
        reason.append("MACD bearish crossover")

    # BUY condition
    if (
        latest["EMA9"] > latest["EMA21"]
        and latest["RSI"] > 55
        and latest["Volume"] > latest["Volume_Avg"] * 1.3
        and latest["Close"] > latest["VWAP"]
        and latest["MACD"] > latest["MACD_SIGNAL"]
    ):
        signal = "BUY"

    # SELL condition
    elif (
        latest["EMA9"] < latest["EMA21"]
        and latest["RSI"] < 45
        and latest["Close"] < latest["VWAP"]
        and latest["MACD"] < latest["MACD_SIGNAL"]
    ):
        signal = "SELL"

    entry = round(float(latest["Close"]), 2)

    # Risk management
    if signal == "BUY":
        stop_loss = round(entry * 0.99, 2)
        target = round(entry * 1.02, 2)

    elif signal == "SELL":
        stop_loss = round(entry * 1.01, 2)
        target = round(entry * 0.98, 2)

    else:
        stop_loss = None
        target = None

    return {
        "signal": signal,
        "entry": entry,
        "stop_loss": stop_loss,
        "target": target,
        "reason": reason
    }