import random
import time
import os
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

otp_store = {}

GMAIL_EMAIL = os.getenv("GMAIL_EMAIL")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")


def send_otp_email(to_email, otp):
    subject = "Your AI Trading Platform Password Reset OTP"

    body = f"""
Your password reset OTP is: {otp}

This OTP is valid for 5 minutes.

If you did not request this, please ignore this email.
"""

    message = MIMEText(body)
    message["Subject"] = subject
    message["From"] = GMAIL_EMAIL
    message["To"] = to_email

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_EMAIL, GMAIL_APP_PASSWORD)
        server.send_message(message)


def generate_otp(email):
    otp = str(random.randint(100000, 999999))

    otp_store[email] = {
        "otp": otp,
        "expires_at": time.time() + 300
    }

    send_otp_email(email, otp)

    return {
        "message": "OTP sent to your email."
    }


def verify_otp(email, otp):
    data = otp_store.get(email)

    if not data:
        return False

    if time.time() > data["expires_at"]:
        return False

    return data["otp"] == otp


def clear_otp(email):
    if email in otp_store:
        del otp_store[email]