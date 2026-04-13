"""
High-level helper to register a complaint:
1) Call the complaints API to get a complaint_id.
2) Persist the complaint with its ID in Mongo.

Intended to be called from the agent flow after slot collection.
"""

from typing import Any, Dict

from complaints_api import create_complaint
from db import insert_complaint


async def register_complaint(doc: Dict[str, Any]) -> str:
    """
    doc should contain: name, address, gender, aadhaar, mobile, complaint_text.
    Returns the complaint_id (from API or locally generated).
    """
    complaint_id = await create_complaint(doc)
    stored = {**doc, "complaint_id": complaint_id}
    await insert_complaint(stored)
    return complaint_id


__all__ = ["register_complaint"]
