"""
Pydantic schemas for request validation and response serialisation.

The cursor is a Base64-encoded JSON object containing the two sort keys
(updated_at, id) of the *last* item on the current page.  This allows
the next request to seek directly to the correct position without any
offset scanning.
"""

from __future__ import annotations

import base64
import json
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Cursor encoding / decoding helpers
# ---------------------------------------------------------------------------

def encode_cursor(updated_at: datetime, product_id: int) -> str:
    """
    Encode pagination state into an opaque, URL-safe cursor string.

    We store the two keyset columns so the next query can use a WHERE
    clause like:
        WHERE (updated_at, id) < (:cursor_updated_at, :cursor_id)
    """
    payload = {
        "updated_at": updated_at.isoformat(),
        "id": product_id,
    }
    return base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()


def decode_cursor(cursor: str) -> dict:
    """
    Decode a cursor string back into the keyset values.

    Returns a dict with keys 'updated_at' (datetime) and 'id' (int).
    Raises ValueError on malformed input.
    """
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        data = json.loads(raw)
        return {
            "updated_at": datetime.fromisoformat(data["updated_at"]),
            "id": int(data["id"]),
        }
    except Exception as exc:
        raise ValueError(f"Invalid cursor: {exc}") from exc


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class ProductOut(BaseModel):
    """Schema for a single product in the API response."""

    id: int
    name: str
    category: str
    price: Decimal
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProductListResponse(BaseModel):
    """
    Paginated list response.

    * items  – the products for the current page
    * next_cursor – opaque string to pass as ?cursor= for the next page;
                    null when there are no more results.
    """

    items: list[ProductOut]
    next_cursor: Optional[str] = None
