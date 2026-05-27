import os
from dotenv import load_dotenv
from growwapi import GrowwAPI

load_dotenv()

GROWW_API_KEY = os.getenv("GROWW_API_KEY")
GROWW_API_SECRET = os.getenv("GROWW_API_SECRET")


def get_groww_client():

    if not GROWW_API_KEY or not GROWW_API_SECRET:
        return None

    access_token = GrowwAPI.get_access_token(
        api_key=GROWW_API_KEY,
        secret=GROWW_API_SECRET
    )

    groww = GrowwAPI(access_token)

    return groww


def test_groww_connection():

    try:
        groww = get_groww_client()

        if not groww:
            return {
                "error": "Groww API key or secret missing in .env"
            }

        quote = groww.get_quote(
            exchange=groww.EXCHANGE_NSE,
            segment=groww.SEGMENT_CASH,
            trading_symbol="RELIANCE"
        )

        return {
            "message": "Groww connection working",
            "quote": quote
        }

    except Exception as e:
        return {
            "error": "Groww connection failed",
            "details": str(e)
        }
    
def get_groww_profile_and_funds():

    try:
        groww = get_groww_client()

        if not groww:
            return {
                "error": "Groww API key or secret missing in .env"
            }

        # Safe account checks
        profile = groww.get_user_profile()
        funds = groww.get_funds()

        return {
            "message": "Groww account connected",
            "profile": profile,
            "funds": funds
        }

    except Exception as e:
        return {
            "error": "Failed to fetch Groww account details",
            "details": str(e)
        }