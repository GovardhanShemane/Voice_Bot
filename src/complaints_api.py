"""
Thin wrapper for creating complaints via an HTTP API.

- Uses env vars:
    COMPLAINTS_API_URL      (base URL, e.g. https://api.example.com)
    COMPLAINTS_API_KEY      (Bearer token or shared key; optional)
- If COMPLAINTS_API_URL is missing, we return a locally generated fake ID
  so upstream flow can be tested offline.
"""

import os
import uuid
from typing import Any, Dict

import httpx
from dotenv import load_dotenv

load_dotenv(".env")

BASE_URL = os.getenv("COMPLAINTS_API_URL")
API_KEY = os.getenv("COMPLAINTS_API_KEY")


def _headers() -> Dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    return headers


async def create_complaint(payload: Dict[str, Any]) -> str:
    """
    Send complaint payload to backend; returns complaint_id.
    Falls back to a fake ID when BASE_URL is not configured.
    """
    if not BASE_URL:
        return f"CMP-{uuid.uuid4().hex[:8].upper()}"

    url = f"{BASE_URL.rstrip('/')}/complaints"

    # basic retry loop for transient failures
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(url, json=payload, headers=_headers())
                resp.raise_for_status()
                data = resp.json()
                return str(
                    data.get("complaint_id")
                    or data.get("id")
                    or data.get("reference")
                    or f"CMP-{uuid.uuid4().hex[:8].upper()}"
                )
        except (httpx.TimeoutException, httpx.HTTPStatusError):
            if attempt == 2:
                raise
            continue


__all__ = ["create_complaint"]
