import os
import time
from datetime import datetime, timedelta, timezone
import jwt
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session
from database import User

# Use Argon2 for password hashing
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


# Authenticate a user with their username and password

# Dummy hash prevents a noticeably faster response
# when the username does not exist
DUMMY_HASH = hash_password("unused-dummy-password")


def authenticate_user(db: Session, username: str, password: str):
    user = db.scalar(
        select(User).where(User.username == username)
    )

    # Check the password hash
    stored_hash = user.password_hash if user else DUMMY_HASH
    valid_password = verify_password(password, stored_hash)

    if user is None or not valid_password:
        return None

    return user


# Create and verify login tokens

def get_jwt_secret():
    secret = os.getenv("EZSHIFT_JWT_SECRET")

    if not secret:
        raise RuntimeError("EZSHIFT_JWT_SECRET is not configured")

    return secret


def create_access_token(user_id: int):
    expires = datetime.now(timezone.utc) + timedelta(minutes=30)

    return jwt.encode(
        {
            "sub": str(user_id),
            "exp": expires,
            "issued_ns": time.time_ns()
        },
        get_jwt_secret(),
        algorithm="HS256"
    )


def get_user_id_from_token(token: str):
    try:
        payload = jwt.decode(
            token,
            get_jwt_secret(),
            algorithms=["HS256"]
        )

        return int(payload["sub"])

    except (jwt.InvalidTokenError, KeyError, ValueError, TypeError):
        return None

def get_token_issue_time(token: str):
    try:
        payload = jwt.decode(
            token,
            get_jwt_secret(),
            algorithms=["HS256"]
        )

        issued_ns = payload.get("issued_ns")

        if type(issued_ns) is not int:
            return None

        return issued_ns

    except jwt.InvalidTokenError:
        return None
