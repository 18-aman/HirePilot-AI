"""Submit an invitation to the configured mail provider without logging PII."""
import os
from html import escape
from urllib.parse import urlencode

import requests


def send_interview_link(recipient_email, session_id, role_name):
    key = os.getenv("RESEND_API_KEY")
    if not key or not recipient_email:
        return "delivery_failed", None
    origin = os.getenv("FRONTEND_URL", "https://hirepilot-backend-jlaw.onrender.com")
    link = escape(origin.rstrip("/") + "/candidate.html?" + urlencode({"token": session_id}), quote=True)
    payload = {
        "from": "HirePilot AI <onboarding@resend.dev>",
        "to": [recipient_email],
        "subject": f"Invitation to Interview for {role_name} - HirePilot AI",
        "html": f'<p>You are invited to interview for {escape(role_name)}.</p>'
                f'<p><a href="{link}">Open interview</a></p><p>Unused invitations expire after 24 hours.</p>',
    }
    try:
        response = requests.post(
            "https://api.resend.com/emails", json=payload, timeout=(4, 12), allow_redirects=False,
            headers={"Authorization": f"Bearer {key}", "Idempotency-Key": f"hirepilot-invite/{session_id}"},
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
