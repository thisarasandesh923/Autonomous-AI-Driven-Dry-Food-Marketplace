"""Recovery settings are opt-in. The API never needs SMTP credentials."""
import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from pydantic import TypeAdapter, EmailStr


def enabled(name: str) -> bool:
    return os.getenv(name, "").lower() in {"1", "true"}


def positive(name: str, default: int, maximum: int = 10000) -> int:
    value = int(os.getenv(name, str(default)))
    if not 1 <= value <= maximum:
        raise ValueError(f"Invalid {name}")
    return value


@dataclass(frozen=True)
class Limits:
    key: bytes = field(repr=False)
    address: int = 3
    forgot_ip: int = 20
    token: int = 5
    reset_ip: int = 20

    @classmethod
    def load(cls):
        key = os.getenv("AUTH_RATE_LIMIT_KEY", "")
        if len(key.encode()) < 32 or key == os.getenv("JWT_SECRET_KEY"):
            raise ValueError("An independent rate limit key is required")
        return cls(key.encode(), positive("RECOVERY_ADDRESS_LIMIT", 3), positive("RECOVERY_FORGOT_IP_LIMIT", 20),
                   positive("RECOVERY_TOKEN_LIMIT", 5), positive("RECOVERY_RESET_IP_LIMIT", 20))


@dataclass(frozen=True)
class MailSettings:
    origin: str
    host: str
    port: int
    security: str
    sender: str = field(repr=False)
    timeout: int
    username: str = field(repr=False)
    password: str = field(repr=False)
    recipient: str | None = field(default=None, repr=False)

    @classmethod
    def load(cls):
        if os.getenv("DRYLEAF_GMAIL_DEMO") or os.getenv("DRYLEAF_GMAIL_WORKER"):
            from scripts.gmail_demo import load
            return load()
        origin = os.getenv("PASSWORD_RESET_FRONTEND_ORIGIN", "").rstrip("/")
        parsed = urlsplit(origin)
        local = parsed.hostname in {"127.0.0.1", "localhost", "::1"}
        if (not parsed.hostname or parsed.username is not None or parsed.path or parsed.query or parsed.fragment
                or parsed.port == 0 or any(c.isspace() or c in "\\?#" for c in origin)
                or not (parsed.scheme == "https" or (local and parsed.scheme == "http"))):
            raise ValueError("Invalid frontend origin")
        host = os.getenv("SMTP_HOST", "")
        port = positive("SMTP_PORT", 1025, 65535)
        security = os.getenv("SMTP_SECURITY", "")
        user = os.getenv("SMTP_USERNAME", "")
        password = os.getenv("SMTP_PASSWORD", "")
        if security == "none":
            if host != "127.0.0.1" or port != 1025 or user or password or not local:
                raise ValueError("Plain SMTP requires local Mailpit")
        elif (os.getenv("DRYLEAF_RECOVERY_MODE") or os.getenv("GITHUB_ACTIONS") or os.getenv("CI")
              or host != "smtp.gmail.com" or not user or not password
              or (port, security) not in {(587, "starttls"), (465, "tls")}):
            raise ValueError("Invalid external SMTP settings")
        sender = os.getenv("SMTP_FROM", "")
        try:
            if TypeAdapter(EmailStr).validate_python(sender) != sender or (user and user != sender):
                raise ValueError
        except ValueError:
            raise ValueError("Invalid mail sender") from None
        return cls(origin, host, port, security, sender, positive("SMTP_TIMEOUT_SECONDS", 10, 30), user, password)
