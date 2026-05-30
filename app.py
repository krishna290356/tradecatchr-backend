import asyncio
import logging
from logging.config import dictConfig

import yfinance as yf
from fastapi import FastAPI, Header, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import DEFAULT_LOCAL_ORIGINS, Settings

settings = Settings.from_env()
cors_origins = list(
    dict.fromkeys(
        list(DEFAULT_LOCAL_ORIGINS) + list(settings.frontend_origins)
    )
)

dictConfig(
    {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "default": {
                "format": "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
            }
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "default",
            }
        },
        "root": {
            "level": settings.log_level,
            "handlers": ["console"],
        },
    }
)

logger = logging.getLogger("tradecatchr.app")
shutdown_event = asyncio.Event()

from groww_broker import test_groww_connection, get_groww_profile_and_funds
from strategy import add_indicators, generate_signal
from backtest import run_backtest
from ai_explainer import explain_trade

from password_reset import generate_otp, verify_otp, clear_otp

from auth import (
    register_user,
    login_user,
    get_user_from_token,
    reset_password
)

from paper_trading import (
    open_paper_trade,
    close_paper_trade,
    get_all_paper_trades,
    update_live_pnl,
    get_portfolio_summary,
    get_equity_curve
)

app = FastAPI(title=settings.app_name)


@app.on_event("startup")
def on_startup():
    shutdown_event.clear()

    missing_required = settings.missing_required_env()
    if missing_required:
        missing = ", ".join(missing_required)
        raise RuntimeError(
            f"Missing required environment variables: {missing}"
        )

    missing_optional = settings.missing_optional_env()
    if missing_optional:
        logger.warning(
            "Optional environment variables not set: %s",
            ", ".join(missing_optional),
        )

    logger.info(
        "Startup complete | env=%s | cors_origins=%s",
        settings.environment,
        ",".join(cors_origins),
    )


@app.on_event("shutdown")
def on_shutdown():
    shutdown_event.set()
    logger.info("Shutdown signal received. Closing active websocket loops.")


app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=settings.cors_allow_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {"message": "Trading AI backend is running"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.environment,
    }


def get_current_user_id(authorization):
    if not authorization:
        return None

    token = authorization.replace("Bearer ", "")
    user = get_user_from_token(token)

    if not user:
        return None

    return user["id"]


@app.get("/analyze/{symbol}")
def analyze_stock(symbol: str):
    try:
        df = yf.download(
            symbol,
            period="60d",
            interval="15m",
            auto_adjust=False
        )

        if df.empty:
            return {"error": "No data found"}

        if hasattr(df.columns, "levels"):
            df.columns = df.columns.get_level_values(0)

        df = df.reset_index()
        df = add_indicators(df)
        df = df.dropna()

        if len(df) < 30:
            return {"error": "Not enough data"}

        signal = generate_signal(df)
        backtest = run_backtest(df)

        final_decision = signal["signal"]
        decision_reason = "Strategy conditions are valid."

        if (
            signal["signal"] == "AVOID"
            or backtest["win_rate"] < 50
            or backtest["profit_factor"] < 1
            or backtest["strategy_quality"] in ["WEAK", "LOW_SAMPLE"]
        ):
            final_decision = "AVOID"
            decision_reason = (
                f"Raw signal is {signal['signal']}, "
                f"but strategy quality is {backtest['strategy_quality']}. "
                f"Win rate: {backtest['win_rate']}%, "
                f"profit factor: {backtest['profit_factor']}, "
                f"net return: {backtest['net_return']}."
            )

        return {
            "symbol": symbol,
            "raw_signal": signal["signal"],
            "final_decision": final_decision,
            "decision_reason": decision_reason,
            "trade_setup": {
                "entry": signal["entry"],
                "stop_loss": signal["stop_loss"],
                "target": signal["target"]
            },
            "technical_reason": signal["reason"],
            "backtest": backtest
        }

    except Exception as e:
        return {
            "error": "Internal server error",
            "details": str(e)
        }


@app.get("/analyze-ai/{symbol}")
def analyze_stock_with_ai(symbol: str):
    result = analyze_stock(symbol)

    if "error" in result:
        return result

    result["ai_explanation"] = explain_trade(result)

    return result


@app.get("/scan")
def scan_stocks():
    symbols = [
        "RELIANCE.NS",
        "TCS.NS",
        "INFY.NS",
        "HDFCBANK.NS",
        "ICICIBANK.NS",
        "SBIN.NS",
        "ITC.NS",
        "LT.NS",
        "AXISBANK.NS",
        "BHARTIARTL.NS",
        "GC=F"
    ]

    results = []

    for symbol in symbols:
        result = analyze_stock(symbol)

        if "error" in result:
            continue

        if (
            result["final_decision"] in ["BUY", "SELL"]
            and result["backtest"]["strategy_quality"] in ["STRONG", "MODERATE"]
        ):
            results.append({
                "symbol": result["symbol"],
                "signal": result["final_decision"],
                "entry": result["trade_setup"]["entry"],
                "stop_loss": result["trade_setup"]["stop_loss"],
                "target": result["trade_setup"]["target"],
                "win_rate": result["backtest"]["win_rate"],
                "profit_factor": result["backtest"]["profit_factor"],
                "strategy_quality": result["backtest"]["strategy_quality"],
                "technical_reason": result["technical_reason"]
            })

    return {
        "total_good_setups": len(results),
        "setups": results
    }


@app.get("/scan-ai")
def scan_stocks_with_ai():
    scan_result = scan_stocks()

    if scan_result["total_good_setups"] == 0:
        return {
            "total_good_setups": 0,
            "setups": [],
            "ai_explanation": "No strong or moderate trade setups found right now. It is better to wait."
        }

    ai_explanation = explain_trade({
        "symbol": "MULTI-STOCK SCAN",
        "raw_signal": "SCAN",
        "final_decision": "REVIEW SETUPS",
        "decision_reason": "Scanner found strong or moderate setups.",
        "trade_setup": scan_result["setups"],
        "technical_reason": "Multiple stock scanner result",
        "backtest": {"scan_result": scan_result}
    })

    scan_result["ai_explanation"] = ai_explanation

    return scan_result


@app.get("/candles/{symbol}")
def get_candles(symbol: str):
    try:
        df = yf.download(
            symbol,
            period="60d",
            interval="15m",
            auto_adjust=False
        )

        if df.empty:
            return {"error": "No candle data found"}

        if hasattr(df.columns, "levels"):
            df.columns = df.columns.get_level_values(0)

        df = df.reset_index()

        candles = []
        time_column = "Datetime" if "Datetime" in df.columns else "Date"

        for _, row in df.iterrows():
            candles.append({
                "time": int(row[time_column].timestamp()),
                "open": round(float(row["Open"]), 2),
                "high": round(float(row["High"]), 2),
                "low": round(float(row["Low"]), 2),
                "close": round(float(row["Close"]), 2)
            })

        return {
            "symbol": symbol,
            "candles": candles
        }

    except Exception as e:
        return {
            "error": "Candle error",
            "details": str(e)
        }


def get_latest_price(symbol: str):
    try:
        df = yf.download(
            symbol,
            period="1d",
            interval="5m",
            auto_adjust=False
        )

        if df.empty:
            return None

        if hasattr(df.columns, "levels"):
            df.columns = df.columns.get_level_values(0)

        latest_price = float(df["Close"].dropna().iloc[-1])

        return round(latest_price, 2)

    except Exception:
        return None


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


@app.post("/register")
def register(data: RegisterRequest):
    return register_user(data.name, data.email, data.password)


@app.post("/login")
def login(data: LoginRequest):
    return login_user(data.email, data.password)


@app.get("/me")
def me(authorization: str = Header(None)):
    if not authorization:
        return {"error": "No token provided"}

    token = authorization.replace("Bearer ", "")
    user = get_user_from_token(token)

    if not user:
        return {"error": "Invalid token"}

    return {"user": user}


@app.get("/forgot-password")
def forgot_password(email: str):
    return generate_otp(email)


@app.get("/reset-password")
def reset_user_password(email: str, otp: str, new_password: str):
    if not verify_otp(email, otp):
        return {"error": "Invalid or expired OTP"}

    result = reset_password(email, new_password)
    clear_otp(email)

    return result


@app.get("/paper-trade/open")
def open_trade(
    symbol: str,
    signal: str,
    entry: float,
    stop_loss: float,
    target: float,
    authorization: str = Header(None)
):
    user_id = get_current_user_id(authorization)

    if not user_id:
        return {"error": "Unauthorized"}

    return open_paper_trade(
        user_id,
        symbol,
        signal,
        entry,
        stop_loss,
        target
    )


@app.get("/paper-trade/close")
def close_trade(
    trade_id: int,
    exit_price: float,
    authorization: str = Header(None)
):
    user_id = get_current_user_id(authorization)

    if not user_id:
        return {"error": "Unauthorized"}

    return close_paper_trade(user_id, trade_id, exit_price)


@app.get("/paper-trade/all")
def all_trades(authorization: str = Header(None)):
    user_id = get_current_user_id(authorization)

    if not user_id:
        return {"error": "Unauthorized"}

    return get_all_paper_trades(user_id)


@app.get("/paper-trade/live")
def live_paper_trades(authorization: str = Header(None)):
    user_id = get_current_user_id(authorization)

    if not user_id:
        return {"error": "Unauthorized"}

    update_live_pnl(user_id, get_latest_price)

    return get_all_paper_trades(user_id)


@app.get("/paper-trade/summary")
def paper_trade_summary(authorization: str = Header(None)):
    user_id = get_current_user_id(authorization)

    if not user_id:
        return {"error": "Unauthorized"}

    update_live_pnl(user_id, get_latest_price)

    return get_portfolio_summary(user_id)


@app.get("/paper-trade/equity-curve")
def paper_trade_equity_curve(authorization: str = Header(None)):
    user_id = get_current_user_id(authorization)

    if not user_id:
        return {"error": "Unauthorized"}

    return get_equity_curve(user_id)


@app.websocket("/ws/price/{symbol}")
async def websocket_price(websocket: WebSocket, symbol: str):
    client = websocket.client.host if websocket.client else "unknown"
    logger.info("WebSocket before accept | client=%s | symbol=%s", client, symbol)
    await websocket.accept()
    logger.info("WebSocket after accept | client=%s | symbol=%s", client, symbol)

    try:
        while not shutdown_event.is_set():
            logger.info("WebSocket before get_latest_price | client=%s | symbol=%s", client, symbol)

            try:
                # yfinance is synchronous; run it in a worker thread to avoid
                # blocking the event loop and dropping unrelated requests.
                price = await asyncio.to_thread(get_latest_price, symbol)
                logger.info(
                    "WebSocket after get_latest_price | client=%s | symbol=%s | price=%s",
                    client,
                    symbol,
                    price,
                )
            except Exception:
                logger.exception("WebSocket price fetch failed | client=%s | symbol=%s", client, symbol)
                await websocket.send_json({
                    "symbol": symbol,
                    "error": "price_fetch_failed",
                    "message": "Unable to fetch latest price"
                })
                await asyncio.sleep(settings.websocket_price_interval_seconds)
                continue

            if price is None:
                await websocket.send_json({
                    "symbol": symbol,
                    "error": "price_fetch_failed",
                    "message": "Unable to fetch latest price"
                })
            else:
                await websocket.send_json({
                    "symbol": symbol,
                    "price": price
                })

            await asyncio.sleep(settings.websocket_price_interval_seconds)
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected | client=%s | symbol=%s", client, symbol)
    except asyncio.CancelledError:
        logger.info("WebSocket cancelled | client=%s | symbol=%s", client, symbol)
        raise
    except Exception:
        logger.exception("WebSocket error | client=%s | symbol=%s", client, symbol)
    finally:
        try:
            await websocket.close()
        except Exception:
            pass


@app.get("/groww/test")
def groww_test():
    return test_groww_connection()


@app.get("/groww/account")
def groww_account():

    return get_groww_profile_and_funds()
