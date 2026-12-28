
"""
IRIS Operator Permission Policy and Confirmation Manager.

This module evaluates permissions and manages short-lived,
single-use confirmation tokens. It does not execute OS actions.
"""

import hashlib
import json
import secrets
import threading
import time

from typing import Any


ACTION_POLICIES = {
    # Ordinary actions
    "application.launch": "immediate",
    "application.close": "immediate",
    "file.open": "immediate",
    "folder.open": "immediate",
    "system.volume.set": "immediate",
    "system.brightness.set": "immediate",
    "repository.clone": "immediate",

    # Sensitive actions
    "software.install": "confirmation_required",
    "software.update": "confirmation_required",
    "software.uninstall": "confirmation_required",
    "file.delete": "confirmation_required",
    "folder.delete": "confirmation_required",
    "system.admin.change": "confirmation_required",
}


CONFIRMATION_TTL_SECONDS = 60

_pending_confirmations = {}
_confirmation_lock = threading.Lock()


def _normalize_action(action: str) -> str:
    if not isinstance(action, str):
        return ""
    return action.strip().casefold()


def _arguments_digest(arguments: dict[str, Any]) -> str:
    """
    Create a stable fingerprint of the exact action arguments.
    Raw arguments are not stored in the confirmation registry.
    """

    serialized = json.dumps(
        arguments,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )

    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def evaluate_action(action: str) -> dict[str, Any]:
    action = _normalize_action(action)

    if not action:
        return {
            "decision": "deny",
            "action": None,
            "requires_confirmation": False,
            "reason": "Invalid or missing action.",
        }

    policy = ACTION_POLICIES.get(action)

    if policy is None:
        return {
            "decision": "deny",
            "action": action,
            "requires_confirmation": False,
            "reason": "This action is not registered in the IRIS permission policy.",
        }

    if policy == "confirmation_required":
        return {
            "decision": "confirmation_required",
            "action": action,
            "requires_confirmation": True,
            "reason": "Explicit user approval is required before this action.",
        }

    return {
        "decision": "allow",
        "action": action,
        "requires_confirmation": False,
        "reason": "This action is permitted by the IRIS permission policy.",
    }


def create_confirmation(
    action: str,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """
    Create a short-lived confirmation for one exact sensitive action.
    """

    action = _normalize_action(action)

    if not isinstance(arguments, dict):
        return {
            "ok": False,
            "reason": "Action arguments must be a dictionary.",
        }

    permission = evaluate_action(action)

    if permission["decision"] != "confirmation_required":
        return {
            "ok": False,
            "reason": "This action does not require a confirmation token.",
        }

    try:
        digest = _arguments_digest(arguments)
    except (TypeError, ValueError):
        return {
            "ok": False,
            "reason": "Action arguments must contain JSON-compatible values.",
        }

    now = time.monotonic()
    token = secrets.token_urlsafe(32)

    with _confirmation_lock:
        # Remove expired requests.
        expired_tokens = [
            key
            for key, value in _pending_confirmations.items()
            if value["expires_at"] <= now
        ]

        for key in expired_tokens:
            _pending_confirmations.pop(key, None)

        _pending_confirmations[token] = {
            "action": action,
            "arguments_digest": digest,
            "expires_at": now + CONFIRMATION_TTL_SECONDS,
        }

    return {
        "ok": True,
        "action": action,
        "confirmation_token": token,
        "expires_in": CONFIRMATION_TTL_SECONDS,
        "message": "Explicit confirmation is required before execution.",
    }


def consume_confirmation(
    token: str,
    action: str,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """
    Consume a confirmation exactly once.

    The token is invalidated even if the supplied action or arguments
    do not match the original request.
    """

    action = _normalize_action(action)

    if not isinstance(token, str) or not token:
        return {
            "approved": False,
            "reason": "Missing confirmation token.",
        }

    if not isinstance(arguments, dict):
        return {
            "approved": False,
            "reason": "Action arguments must be a dictionary.",
        }

    permission = evaluate_action(action)

    if permission["decision"] != "confirmation_required":
        return {
            "approved": False,
            "reason": "This action is not registered as confirmation-required.",
        }

    try:
        digest = _arguments_digest(arguments)
    except (TypeError, ValueError):
        return {
            "approved": False,
            "reason": "Invalid action arguments.",
        }

    with _confirmation_lock:
        confirmation = _pending_confirmations.pop(token, None)

    if confirmation is None:
        return {
            "approved": False,
            "reason": "Confirmation is invalid, expired, or already used.",
        }

    if confirmation["expires_at"] <= time.monotonic():
        return {
            "approved": False,
            "reason": "Confirmation has expired.",
        }

    if (
        confirmation["action"] != action
        or confirmation["arguments_digest"] != digest
    ):
        return {
            "approved": False,
            "reason": "Confirmation does not match this exact action and its arguments.",
        }

    return {
        "approved": True,
        "action": action,
        "reason": "Confirmation accepted. The action may proceed to its dedicated handler.",
    }
