import os
import hashlib
from datetime import datetime, timedelta

from dotenv import load_dotenv
from jose import jwt
from supabase import create_client


load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

SECRET_KEY = os.getenv("JWT_SECRET")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def verify_password(plain_password, hashed_password):
    return hash_password(plain_password) == hashed_password


def create_access_token(data):
    to_encode = data.copy()

    expire = datetime.utcnow() + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    to_encode.update({
        "exp": expire
    })

    token = jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return token


def register_user(name, email, password):
    existing = (
        supabase
        .table("users")
        .select("*")
        .eq("email", email)
        .execute()
    )

    if existing.data:
        return {
            "error": "User already exists"
        }

    password_hash = hash_password(password)

    result = (
        supabase
        .table("users")
        .insert({
            "name": name,
            "email": email,
            "password_hash": password_hash
        })
        .execute()
    )

    if not result.data:
        return {
            "error": "Failed to register user"
        }

    new_user = result.data[0]

    token = create_access_token({
        "user_id": new_user["id"],
        "email": new_user["email"]
    })

    return {
        "message": "User registered successfully",
        "token": token,
        "user": {
            "id": new_user["id"],
            "name": new_user["name"],
            "email": new_user["email"]
        }
    }


def login_user(email, password):
    result = (
        supabase
        .table("users")
        .select("*")
        .eq("email", email)
        .execute()
    )

    if not result.data:
        return {
            "error": "Invalid email or password"
        }

    user = result.data[0]

    if not verify_password(password, user["password_hash"]):
        return {
            "error": "Invalid email or password"
        }

    token = create_access_token({
        "user_id": user["id"],
        "email": user["email"]
    })

    return {
        "message": "Login successful",
        "token": token,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }
    }


def get_user_from_token(token):
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("user_id")

        result = (
            supabase
            .table("users")
            .select("id, name, email")
            .eq("id", user_id)
            .execute()
        )

        if result.data:
            return result.data[0]

        return None

    except:
        return None


def reset_password(email, new_password):
    result = (
        supabase
        .table("users")
        .select("*")
        .eq("email", email)
        .execute()
    )

    if not result.data:
        return {
            "error": "User not found"
        }

    password_hash = hash_password(new_password)

    update_result = (
        supabase
        .table("users")
        .update({
            "password_hash": password_hash
        })
        .eq("email", email)
        .execute()
    )

    if not update_result.data:
        return {
            "error": "Failed to reset password"
        }

    return {
        "message": "Password reset successful"
    }