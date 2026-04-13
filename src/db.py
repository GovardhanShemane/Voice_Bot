import os
import logging
from dotenv import load_dotenv

load_dotenv(".env")

logger = logging.getLogger("db")

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB = os.getenv("MONGODB_DB", "mp_voice_bot")
MONGODB_COMPLAINTS_COLLECTION = os.getenv("MONGODB_COMPLAINTS_COLLECTION", "complaints")

# Lazy init — only connect when actually needed, so a missing Mongo
# doesn't crash the agent at startup.
_client = None
_complaints = None


def _get_collection():
    global _client, _complaints
    if _complaints is None:
        from motor.motor_asyncio import AsyncIOMotorClient
        _client = AsyncIOMotorClient(MONGODB_URI)
        db = _client[MONGODB_DB]
        _complaints = db[MONGODB_COMPLAINTS_COLLECTION]
    return _complaints


async def insert_complaint(doc: dict) -> str:
    try:
        col = _get_collection()
        result = await col.insert_one(doc)
        logger.info("Complaint saved to MongoDB: %s", result.inserted_id)
        return str(result.inserted_id)
    except Exception as e:
        logger.warning("MongoDB not available, skipping DB save: %s", e)
        return ""


async def close_client() -> None:
    if _client:
        await _client.close()


__all__ = ["insert_complaint", "close_client"]
