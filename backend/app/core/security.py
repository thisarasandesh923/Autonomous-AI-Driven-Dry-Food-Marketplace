
import os
from pathlib import Path
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from pwdlib import PasswordHash

# Load environment variables
if not os.getenv("DRYLEAF_RECOVERY_MODE"):
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing in .env")

# Password hashing
password_hash = PasswordHash.recommended()


def hash_password(password: str):
    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str):
    return password_hash.verify(plain_password, hashed_password)


# Generate JWT access token
def create_access_token(user_id: int, auth_version: int = 0) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "exp": expire,
        "ver": auth_version,
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=ALGORITHM
    )


# Verify JWT access token
def verify_access_token(token: str) -> tuple[int, int] | None:
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "ver"]},
        )

        user_id = payload.get("sub")

        version = payload["ver"]
        if (not isinstance(user_id, str) or not user_id.isascii() or not user_id.isdecimal()
                or len(user_id) > 10 or not 1 <= int(user_id) <= 2_147_483_647
                or type(version) is not int or version < 0 or type(payload["exp"]) is not int):
            return None

        return int(user_id), version

    except (jwt.InvalidTokenError, TypeError, ValueError, OverflowError):
        return None
