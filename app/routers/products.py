"""
Products API router.

Endpoints
─────────
GET /products
    Browse products with cursor-based pagination and optional category filter.

Query Parameters
────────────────
    limit    : int  (1–100, default 20)  – page size
    cursor   : str  (optional)           – opaque cursor from a previous response
    category : str  (optional)           – filter by product category

Response
────────
    {
      "items": [ ... ],
      "next_cursor": "<base64 string>" | null
    }
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.crud import get_products
from app.database import get_db
from app.schemas import (
    ProductListResponse,
    ProductOut,
    decode_cursor,
    encode_cursor,
)

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=ProductListResponse)
def list_products(
    limit: int = Query(default=20, ge=1, le=100, description="Page size"),
    cursor: Optional[str] = Query(default=None, description="Pagination cursor from previous response"),
    category: Optional[str] = Query(default=None, description="Filter by category"),
    db: Session = Depends(get_db),
):
    """
    List products with cursor-based (keyset) pagination.

    **First page** – call without a cursor:
        GET /products?limit=20

    **Next page** – pass the `next_cursor` value from the previous response:
        GET /products?limit=20&cursor=<encoded_cursor>

    **With filter**:
        GET /products?category=Electronics&limit=20

    The cursor encodes the `(updated_at, id)` of the last item returned.
    The server seeks to that position in the index and returns the next
    `limit` rows.  This approach:
      • runs in constant time regardless of page depth
      • never produces duplicates or gaps, even when rows are inserted
        or updated concurrently
    """

    # ── Decode cursor if provided ────────────────────────────────────
    cursor_updated_at = None
    cursor_id = None

    if cursor:
        try:
            decoded = decode_cursor(cursor)
            cursor_updated_at = decoded["updated_at"]
            cursor_id = decoded["id"]
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid cursor")

    # ── Fetch one extra row to detect if there is a next page ────────
    products = get_products(
        db,
        limit=limit + 1,
        cursor_updated_at=cursor_updated_at,
        cursor_id=cursor_id,
        category=category,
    )

    # ── Determine next_cursor ────────────────────────────────────────
    next_cursor = None
    if len(products) > limit:
        # There are more results – trim the extra row and build cursor
        products = products[:limit]
        last = products[-1]
        next_cursor = encode_cursor(last.updated_at, last.id)

    # ── Serialise ────────────────────────────────────────────────────
    items = [ProductOut.model_validate(p) for p in products]

    return ProductListResponse(items=items, next_cursor=next_cursor)
