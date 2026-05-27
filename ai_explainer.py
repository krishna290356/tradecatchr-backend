import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

def explain_trade(result):

    prompt = f"""
Explain this trading analysis in simple words.

Symbol: {result["symbol"]}
Raw Signal: {result["raw_signal"]}
Final Decision: {result["final_decision"]}
Decision Reason: {result["decision_reason"]}
Trade Setup: {result["trade_setup"]}
Technical Reasons: {result["technical_reason"]}
Backtest: {result["backtest"]}

Rules:
- Be clear and short.
- If final decision is AVOID, explain why.
- Do not promise profit.
- Mention risk.
- If raw_signal is SELL, say sell/short entry, not buy entry.
- Explain only from given data.
"""

    try:

        response = client.chat.completions.create(
            model="openai/gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You are a careful trading assistant. You explain signals based only on provided data."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.3,
            max_tokens=500
        )

        return response.choices[0].message.content

    except Exception as e:
        return f"AI explanation unavailable right now. Reason: {str(e)}"