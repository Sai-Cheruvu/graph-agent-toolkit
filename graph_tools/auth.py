"""MSAL client-credentials token acquisition."""

from __future__ import annotations

import base64
import json
import os
from typing import Any


def acquire_token() -> str:  # pragma: no cover - requires a tenant
    import msal

    tenant = os.environ["GRAPH_TENANT_ID"]
    app = msal.ConfidentialClientApplication(
        client_id=os.environ["GRAPH_CLIENT_ID"],
        client_credential=os.environ["GRAPH_CLIENT_SECRET"],
        authority=f"https://login.microsoftonline.com/{tenant}",
    )
    result = app.acquire_token_for_client(
        scopes=["https://graph.microsoft.com/.default"]
    )
    if "access_token" not in result:
        raise RuntimeError(result.get("error_description", "token acquisition failed"))
    return result["access_token"]


def decode_claims(token: str) -> dict[str, Any]:
    """Read the payload of a JWT without verifying it.

    Verification is the resource server's job; Graph does it. Here the claims
    are only used to decide which tools to expose, so a tampered token buys
    nothing — Graph would still reject the call.
    """
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))
