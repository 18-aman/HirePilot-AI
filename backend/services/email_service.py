"""Submit an invitation to the configured mail provider without logging PII."""
import os
from dataclasses import dataclass
from email.utils import parseaddr
from html import escape
from urllib.parse import urlencode, urlsplit

import requests
from .invitation_email_proof import sign_invitation, verification_key


@dataclass(frozen=True, repr=False)
class InvitationMailSettings:
    api_key: str
    sender: str
    origin: str
    proof_key: bytes


def invitation_mail_settings():
    if os.getenv("HIREPILOT_EMAIL_DISPATCH") != "1":
        return None
    key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("HIREPILOT_EMAIL_FROM", "").strip()
    origin = os.getenv("FRONTEND_URL", "").strip()
    address = parseaddr(sender)[1]
    proof_key = verification_key()
    try:
        parsed = urlsplit(origin)
        host = parsed.hostname
    except ValueError:
        return None
    if (
        not key or not proof_key or "\r" in sender or "\n" in sender
        or "@" not in address or address.rsplit("@", 1)[1].lower() == "resend.dev"
        or parsed.scheme != "https" or not host or "." not in host or host.endswith((".localhost", ".local"))
        or parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment
    ):
        return None
    return InvitationMailSettings(key, sender, origin.rstrip("/"), proof_key)


def send_interview_link(recipient_email, session_id, role_name, *, settings=None):
    settings = settings or invitation_mail_settings()
    if settings is None or not recipient_email:
        return "delivery_failed", None
    fragment = urlencode({"token": session_id, "verify": sign_invitation(session_id, settings.proof_key)})
    link = escape(settings.origin + "/app/candidate#" + fragment, quote=True)
    payload = {
        "from": settings.sender,
        "to": [recipient_email],
        "subject": f"Invitation to Interview for {role_name} - HirePilot AI",
        "html": f'<p>You are invited to interview for {escape(role_name)}.</p>'
                f'<p><a href="{link}">Verify email and open interview</a></p>'
                '<p>This link is private. Unused invitations expire after 24 hours.</p>',
    }
    try:
        response = requests.post(
            "https://api.resend.com/emails", json=payload, timeout=(4, 12), allow_redirects=False,
            headers={"Authorization": f"Bearer {settings.api_key}", "Idempotency-Key": f"hirepilot-invite/{session_id}"},
        )
        if response.status_code in (200, 201, 202):
            data = response.json()
            ident = data.get("id") if isinstance(data, dict) else None
            return ("provider_accepted", ident) if isinstance(ident, str) and ident else ("delivery_unknown", None)
        if 400 <= response.status_code < 500 and response.status_code not in (408, 409):
            return "delivery_failed", None
    except (requests.RequestException, ValueError):
        pass
    return "delivery_unknown", None
