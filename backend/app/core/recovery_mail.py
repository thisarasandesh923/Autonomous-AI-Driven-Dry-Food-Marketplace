"""DryLeaf transactional mail. Logging and SMTP debug output stay disabled here."""
import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage
from html import escape

from app.core.recovery_config import MailSettings


def build_message(settings: MailSettings, recipient: str, name: str, created: datetime,
                  token: str | None = None) -> EmailMessage:
    if token is not None:
        subject = "Reset your DryLeaf password"
        intro = "We received a request to reset your password. This single-use link expires in 15 minutes."
        action = "Reset Password"
        url = f"{settings.origin}/reset-password#token={token}"
        advice = "If you didn’t request this, you can ignore this email. Your password is still the same."
    else:
        subject = "Your DryLeaf password has been changed"
        stamp = created.astimezone(timezone.utc).strftime("%d %B %Y at %H:%M UTC")
        intro = f"Your password changed on {stamp}. All previous sessions have been signed out."
        action = "Log in to DryLeaf"
        url = f"{settings.origin}/login"
        advice = "If this was unexpected, secure your email account and request a new password reset immediately."
    message = EmailMessage()
    message["From"] = settings.sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(f"DryLeaf\n\nHello {name},\n\n{intro}\n\n{action}\n{url}\n\n{advice}\n\nDryLeaf Marketplace")
    link = escape(url, quote=True)
    message.add_alternative(f"""<!doctype html>
<html lang="en"><head><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="background:#f7f5ee;margin:0;padding:24px 12px;color:#203329;font:16px/1.6 Arial,sans-serif">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0"
 style="max-width:560px;margin:auto;background:#fff;border-radius:12px">
<tr><td style="background:#164734;padding:18px 28px;color:#fff;font:bold 28px Georgia,serif;border-radius:12px 12px 0 0">
DryLeaf</td></tr><tr><td style="padding:24px 28px">
<h1 style="font: bold 26px/1.25 Georgia,serif;margin:0 0 20px">{escape(subject)}</h1>
<p>Hello {escape(name)},</p><p>{escape(intro)}</p>
<p style="margin:28px 0"><a href="{link}" style="background:#164734;color:#fff;padding:14px 20px;
display:inline-block;text-decoration:none;border-radius:6px;font-weight:bold">{action}</a></p>
<p style="font-size:14px">You can also open this link directly<br>
<a style="color:#164734;word-break:break-all" href="{link}">{link}</a></p>
<p>{escape(advice)}</p></td></tr>
<tr><td style="padding:16px 28px;border-top:1px solid #d4dbd2;color:#53625a;font-size:13px">
DryLeaf Marketplace · Account security</td></tr></table></body></html>""", subtype="html")
    return message


def deliver(settings: MailSettings, message: EmailMessage) -> None:
    if settings.recipient is not None:
        if (message.get_all("To") != [settings.recipient] or any(
                key in message for key in ("Cc", "Bcc", "Resent-To", "Resent-Cc", "Resent-Bcc"))):
            raise ValueError("Unauthorized demo recipient")
    context = ssl.create_default_context()
    if settings.security == "tls":
        smtp = smtplib.SMTP_SSL(settings.host, settings.port, timeout=settings.timeout, context=context)
    else:
        smtp = smtplib.SMTP(settings.host, settings.port, timeout=settings.timeout)
    with smtp:
        if settings.security == "starttls":
            smtp.starttls(context=context)
        if settings.username:
            smtp.login(settings.username, settings.password)
        if settings.recipient is not None:
            smtp.send_message(message, to_addrs=[settings.recipient])
        else:
            smtp.send_message(message)
