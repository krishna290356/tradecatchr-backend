import random
import time
import os
import smtplib
import logging
import socket
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

otp_store = {}
logger = logging.getLogger("tradecatchr.password_reset")

GMAIL_EMAIL = (os.getenv("GMAIL_EMAIL") or "").strip()
GMAIL_APP_PASSWORD = (os.getenv("GMAIL_APP_PASSWORD") or "").strip()


def _mask_email(email):
    if not email or "@" not in email:
        return "***"

    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*"
    else:
        masked_local = local[0] + ("*" * (len(local) - 2)) + local[-1]

    return f"{masked_local}@{domain}"


def _public_otp_error_message(error):
    if isinstance(error, smtplib.SMTPAuthenticationError):
        return "Gmail authentication failed"

    if isinstance(
        error,
        (
            smtplib.SMTPConnectError,
            smtplib.SMTPServerDisconnected,
            TimeoutError,
            ConnectionError,
            socket.timeout,
            socket.gaierror,
        ),
    ):
        return "SMTP connection failed"

    if isinstance(error, smtplib.SMTPException):
        return "SMTP send failed"

    if isinstance(error, RuntimeError):
        return str(error)

    return "Failed to send OTP. Please try again later."


def send_otp_email(to_email, otp):
    if not GMAIL_EMAIL or not GMAIL_APP_PASSWORD:
        raise RuntimeError(
            "Missing GMAIL_EMAIL or GMAIL_APP_PASSWORD environment variable."
        )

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

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
        server.login(GMAIL_EMAIL, GMAIL_APP_PASSWORD)
        server.send_message(message)


def generate_otp(email):
    otp = str(random.randint(100000, 999999))

    try:
        send_otp_email(email, otp)

        otp_store[email] = {
            "otp": otp,
            "expires_at": time.time() + 300
        }

        return {
            "message": "OTP sent to your email."
        }
    except Exception as e:
        logger.exception(
            "Failed to send OTP | email=%s | error=%s",
            _mask_email(email),
            str(e),
        )
        return {"error": _public_otp_error_message(e)}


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