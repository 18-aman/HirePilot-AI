"""Mailbox proof carried by the emailed link and sent in a candidate-only header."""
from contextvars import ContextVar
import hashlib
import hmac
import os
import re

from fastapi import HTTPException


_request_proof = ContextVar("candidate_email_proof", default=None)


def verification_key():
    value = os.getenv("HIREPILOT_EMAIL_VERIFICATION_SECRET", "")
    if not value:
        return None
    if not re.fullmatch(r"[0-9a-fA-F]{64}", value):
        raise RuntimeError("Invitation email verification needs a 32-byte hex secret.")
    return bytes.fromhex(value)


def sign_invitation(session_id, key):
    return hmac.new(key, b"hirepilot-invitation-v1\x00" + session_id.encode(), hashlib.sha256).hexdigest()


def set_request_proof(value):
    return _request_proof.set(value)


def reset_request_proof(token):
    _request_proof.reset(token)


def require_invitation_proof(session_id):
    proof = _request_proof.get()
    # Workflow calls from the trusted server, such as the deadline sweeper,
    # have no candidate HTTP request context.
    if proof is None:
        return
    key = verification_key()
    if key and (not session_id or not re.fullmatch(r"[0-9a-f]{64}", proof)
                or not hmac.compare_digest(proof, sign_invitation(session_id, key))):
        raise HTTPException(403, "Open the private interview link from your invitation email.")
