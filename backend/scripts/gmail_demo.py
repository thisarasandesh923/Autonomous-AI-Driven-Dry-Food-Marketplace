"""Local, single-recipient demonstration. Only the worker reads the saved credential."""
import getpass
import json
import os
import re
import sys
import warnings
from uuid import uuid4

from app.core.recovery_config import MailSettings
from scripts import password_recovery as setup

FILE = "gmail.json"


def require_file():
    setup.safe_path(setup.ROOT)
    path = setup.ROOT / FILE
    setup.require(path.is_file(), "Run configure-gmail first.")
    return setup.safe_path(path)


def settings(sender, password, port, recipient, *, origin):
    if not all(isinstance(value, str) for value in (sender, password, port, recipient)):
        raise ValueError("Invalid Gmail configuration")
    if (not re.fullmatch(r"[a-z0-9]+(?:\.[a-z0-9]+)*@gmail\.com", sender)
            or recipient != sender or not re.fullmatch("[A-Za-z0-9]{16}", password)
            or port not in {"587", "465"}):
        raise ValueError("Invalid Gmail configuration")
    return MailSettings(origin, "smtp.gmail.com", int(port),
                        "starttls" if port == "587" else "tls", sender, 10, sender, password, recipient)


def load():
    from scripts.recovery_runtime import gmail_schema

    try:
        gmail_schema()
        setup.require(os.getenv("DRYLEAF_GMAIL_WORKER") == "1", "Worker only.")
        require_file()
        return settings(**json.loads(setup.file_text(FILE)), origin=os.environ["PASSWORD_RESET_FRONTEND_ORIGIN"])
    except (setup.SetupError, OSError, TypeError, ValueError):
        raise ValueError("Invalid Gmail demo configuration") from None


def manage(*, remove):
    setup.load_state()
    if remove:
        require_file().unlink()
        print("Local Gmail settings removed. Revoke the App Password in your Google account.")
        return
    setup.require(sys.stdin.isatty(), "Run configure-gmail in an interactive terminal.")
    setup.secure_directory()
    setup.command(["git", "check-ignore", "-q", "--", ".password-recovery/" + FILE])
    try:
        sender = input("Your sending Gmail address: ").strip().lower()
        recipient = input("Confirm this same address as the ONLY authorized recipient: ").strip().lower()
        port = input("Port (587 STARTTLS or 465 TLS) [587]: ").strip() or "587"
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass("Google App Password only (hidden): ").replace(" ", "")
        data = dict(sender=sender, recipient=recipient, port=port, password=password)
        settings(**data, origin="http://127.0.0.1:58101")
    except (ValueError, EOFError, getpass.GetPassWarning):
        raise setup.SetupError("Check the Gmail addresses, port and 16-character App Password.") from None
    temp = FILE + "." + uuid4().hex
    try:
        setup.write_private(temp, json.dumps(data))
        os.replace(setup.ROOT / temp, setup.ROOT / FILE)
    finally:
        (setup.ROOT / temp).unlink(missing_ok=True)
    print("Private settings saved. No email sent.")
