"""Offline Gmail checks. No real account or SMTP connection is used."""
import json
import os
import secrets
import smtplib
import ssl
from datetime import datetime, timezone
from unittest.mock import Mock, patch

import pytest

from app.core import recovery_mail as mail
from app.core.recovery_config import MailSettings
from scripts import gmail_demo as demo, password_recovery as setup, recovery_runtime as runtime

ADDRESS = "dryleaf.fixture@gmail.com"
ORIGIN = "http://127.0.0.1:58101"


@pytest.fixture
def private(monkeypatch, tmp_path):
    monkeypatch.setattr(setup, "ROOT", tmp_path)
    for key in ("CI", "GITHUB_ACTIONS", "DRYLEAF_PG_TARGET"):
        monkeypatch.delenv(key, raising=False)
    for key, value in dict(DRYLEAF_GMAIL_DEMO="1", DRYLEAF_GMAIL_WORKER="1", DRYLEAF_RECOVERY_MODE="dev",
                           DRYLEAF_RECOVERY_SCHEMA="gmail_demo_" + "a" * 32, DB_HOST="127.0.0.1", DB_PORT="55433",
                           DB_USER=setup.app_role("dev"), DB_NAME=setup.DATABASES["dev"],
                           PASSWORD_RESET_FRONTEND_ORIGIN=ORIGIN).items():
        monkeypatch.setenv(key, value)
    data = dict(sender=ADDRESS, recipient=ADDRESS, password=secrets.token_hex(8), port="587")
    setup.write_private(demo.FILE, json.dumps(data))
    return data


@pytest.mark.parametrize("key,value", [
    ("DB_HOST", "localhost"), ("DB_PORT", "5432"), ("DB_NAME", "dryleaf_db"), ("DB_NAME", setup.DATABASES["test"]),
    ("DB_USER", "postgres"), ("DRYLEAF_RECOVERY_SCHEMA", "public"), ("DRYLEAF_RECOVERY_MODE", "test"),
    ("DRYLEAF_GMAIL_DEMO", ""), ("DRYLEAF_GMAIL_WORKER", ""), ("CI", "true"), ("GITHUB_ACTIONS", "true"),
    ("PASSWORD_RESET_FRONTEND_ORIGIN", "https://example.com"),
])
def test_worker_only_and_isolated(private, monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with patch.object(setup, "file_text") as read, pytest.raises(ValueError):
        MailSettings.load()
    read.assert_not_called()


@pytest.mark.parametrize("key,value", [
    ("recipient", "other@example.com"), ("sender", "other@gmail.com"), ("password", ""),
    ("password", "bad"), ("port", "25"), ("port", "1025"), ("security", "none"),
])
def test_invalid_private_file(private, key, value):
    (setup.ROOT / demo.FILE).write_text(json.dumps({**private, key: value}))
    with pytest.raises(ValueError) as error:
        MailSettings.load()
    assert private["password"] not in str(error.value)


@pytest.mark.parametrize("port", ["587", "465"])
@pytest.mark.parametrize("reset", [True, False])
def test_authenticated_delivery(private, port, reset):
    (setup.ROOT / demo.FILE).write_text(json.dumps({**private, "port": port}))
    settings = MailSettings.load()
    assert private["password"] not in repr(settings)
    token = secrets.token_urlsafe(32)
    message = mail.build_message(settings, ADDRESS, "<buyer>", datetime.now(timezone.utc), token if reset else None)
    plain, html = (part.get_content() for part in message.iter_parts())
    assert "&lt;buyer&gt;" in html and "<buyer>" not in html
    for body in (plain, html):
        assert (ORIGIN + "/reset-password#token=" + token if reset else ORIGIN + "/login") in body
        assert (token in body) == reset
        assert ("15 minutes" if reset else "previous sessions") in body
    with patch.object(smtplib, "SMTP") as smtp, patch.object(smtplib, "SMTP_SSL") as implicit:
        mail.deliver(settings, message)
        factory, unused = (smtp, implicit) if port == "587" else (implicit, smtp)
        unused.assert_not_called()
        assert factory.call_args.args == ("smtp.gmail.com", int(port))
        assert factory.call_args.kwargs["timeout"] == 10
        # The implementation uses the original object inside its context manager.
        client = factory.return_value
        if port == "587":
            context = client.starttls.call_args.kwargs["context"]
            assert client.method_calls[0][0] == "starttls"
        else:
            client.starttls.assert_not_called()
            context = factory.call_args.kwargs["context"]
        assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
        client.login.assert_called_once_with(ADDRESS, private["password"])
        client.send_message.assert_called_once_with(message, to_addrs=[ADDRESS])


@pytest.mark.parametrize("reset", [True, False])
@pytest.mark.parametrize("extra", ["To", "Bcc", "Cc"])
def test_allowlist_before_connection(private, reset, extra):
    settings = MailSettings.load()
    message = mail.build_message(settings, ADDRESS, "Buyer", datetime.now(timezone.utc),
                                 secrets.token_urlsafe(32) if reset else None)
    if extra == "To":
        del message["To"]
    message[extra] = "other@example.com"
    with patch.object(smtplib, "SMTP") as connect, pytest.raises(ValueError):
        mail.deliver(settings, message)
    connect.assert_not_called()


@pytest.mark.parametrize("mode", ["dev", "test"])
def test_inherited_smtp_scrubbed(monkeypatch, mode):
    monkeypatch.setattr(os, "environ", dict(os.environ))
    os.environ.update(SMTP_PASSWORD=secrets.token_hex(8), VITE_SMTP_PASSWORD="blocked", DRYLEAF_GMAIL_DEMO="1",
                      SMTP_HOST="smtp.gmail.com", SMTP_SECURITY="starttls", SMTP_PORT="587", SMTP_USERNAME=ADDRESS)
    state = {"ports": {"pg": 55433, "smtp": 1025, "mail": 8025}}
    with (patch.object(setup, "load_state", return_value=state), patch.object(setup, "Docker"),
          patch.object(setup, "open_admin"), patch.object(setup, "environment_for", return_value={}),
          patch.object(setup, "verify_migrated"), patch.object(setup, "write_private"),
          patch.object(setup, "file_text", return_value="unused")):
        runtime.configure(mode)
    assert MailSettings.load().host == "127.0.0.1"
    assert not any("SMTP" in key for key in runtime.node_env("local", "api"))
    os.environ.update(SMTP_HOST="smtp.gmail.com", SMTP_PORT="587", SMTP_SECURITY="starttls",
                      SMTP_USERNAME=ADDRESS, SMTP_FROM=ADDRESS, SMTP_PASSWORD=secrets.token_hex(8))
    with pytest.raises(ValueError):
        MailSettings.load()


@pytest.mark.parametrize("error,expected", [
    (smtplib.SMTPAuthenticationError(454, b"private-response"), "transient"),
    (smtplib.SMTPAuthenticationError(535, b"private-response"), "permanent"),
    (ssl.SSLCertVerificationError("private-response"), "permanent"),
    (TimeoutError("private-response"), "ambiguous"),
    (smtplib.SMTPRecipientsRefused({ADDRESS: (550, b"private-response")}), "permanent"),
])
def test_worker_redaction(private, error, expected, caplog, monkeypatch):
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_hex(32))
    from app.core import recovery_mail_worker as worker

    settings = MailSettings.load()
    message = mail.build_message(settings, ADDRESS, "Buyer", datetime.now(timezone.utc))
    with (patch.object(worker, "claim", return_value=(1, 2)), patch.object(worker, "finish") as finish,
          patch.object(worker, "prepare", return_value=(message, 1)), patch.object(smtplib, "SMTP") as smtp):
        client = smtp.return_value
        if isinstance(error, ssl.SSLError):
            client.starttls.side_effect = error
        elif isinstance(error, smtplib.SMTPAuthenticationError):
            client.login.side_effect = error
        else:
            client.send_message.side_effect = error
        assert worker.process_one(Mock(), settings)
        assert finish.call_args.args[-1] == expected
        assert all(item not in caplog.text for item in (ADDRESS, "private-response", private["password"]))


@pytest.mark.parametrize("override", [
    {"SMTP_SECURITY": "none"}, {"SMTP_PASSWORD": ""}, {"SMTP_USERNAME": ""},
    {"SMTP_FROM": "other@example.com"}, {"SMTP_PORT": "465"}, {"SMTP_HOST": "127.0.0.1"},
])
def test_external_config_rejects_unsafe_overrides(monkeypatch, override):
    for key in ("DRYLEAF_RECOVERY_MODE", "CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(key, raising=False)
    values = dict(PASSWORD_RESET_FRONTEND_ORIGIN="https://example.com", SMTP_SECURITY="starttls",
                  SMTP_HOST="smtp.gmail.com", SMTP_PORT="587", SMTP_USERNAME=ADDRESS, SMTP_FROM=ADDRESS,
                  SMTP_PASSWORD=secrets.token_hex(8))
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    assert MailSettings.load().recipient is None
    for key, value in override.items():
        monkeypatch.setenv(key, value)
    with pytest.raises(ValueError):
        MailSettings.load()


def test_manage_rotate_remove(private, monkeypatch, capsys):
    monkeypatch.setattr(setup, "load_state", Mock())
    monkeypatch.setattr(setup, "secure_directory", Mock())
    monkeypatch.setattr(setup, "command", Mock())
    monkeypatch.setattr(demo.sys, "stdin", Mock(isatty=lambda: True))
    password = secrets.token_hex(8)
    with patch("builtins.input", side_effect=[ADDRESS, ADDRESS, ""]), patch.object(
        demo.getpass, "getpass", return_value=password
    ):
        demo.manage(remove=False)
    assert MailSettings.load().password == password
    demo.manage(remove=True)
    assert not (setup.ROOT / demo.FILE).exists()
    assert password not in str(capsys.readouterr())
