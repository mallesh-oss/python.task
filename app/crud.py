"""
CRUD (data-access) layer for products.

This module contains the core query logic for cursor-based (keyset)
pagination.  The approach avoids OFFSET entirely; instead it uses a
WHERE clause to "seek" past already-seen rows:

    WHERE (updated_at, id) < (:cursor_updated_at, :cursor_id)

Combined with ORDER BY updated_at DESC, id DESC and appropriate
composite indexes, this gives O(log N) seek time regardless of how
deep into the result set the user has scrolled.

WHY KEYSET PAGINATION?
──────────────────────
• OFFSET pagination degrades as the offset grows because PostgreSQL must
  still scan and discard all the skipped rows.
• Keyset pagination always reads exactly `limit` rows from the index –
  constant time.
• It is immune to phantom reads: if new rows are inserted with a newer
  updated_at, they appear *before* the cursor position and do not shift
  existing rows, so the user never sees duplicates or misses products.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import and_, tuple_
from sqlalchemy.orm import Session

from app.models import Product


def get_products(
    db: Session,
    *,
    limit: int = 20,
    cursor_updated_at: Optional[datetime] = None,
    cursor_id: Optional[int] = None,
    category: Optional[str] = None,
) -> list[Product]:
    """
    Fetch a page of products using cursor-based pagination.

    Parameters
    ----------
    db : Session
        Active SQLAlchemy session.
    limit : int
        Maximum number of products to return (page size).
    cursor_updated_at, cursor_id : optional
        The keyset values from the last item of the previous page.
        When both are provided the query seeks past that row.
    category : str, optional
        If provided, filter products to this category.

    Returns
    -------
    list[Product]
        Up to `limit` products ordered by (updated_at DESC, id DESC).

    SQL equivalent (without category filter):
    -----------------------------------------
    SELECT *
    FROM products
    WHERE (updated_at, id) < (:cursor_updated_at, :cursor_id)
    ORDER BY updated_at DESC, id DESC
    LIMIT :limit;

    The tuple comparison `(updated_at, id) < (?, ?)` is a single
    condition that PostgreSQL evaluates as:

        updated_at < ?
        OR (updated_at = ? AND id < ?)

    This is the standard "seek method" for keyset pagination.
    """

    query = db.query(Product)

    # ── Category filter ──────────────────────────────────────────────
    if category:
        query = query.filter(Product.category == category)

    # ── Cursor seek condition ────────────────────────────────────────
    # Uses SQLAlchemy's tuple_() for the row-value comparison which
    # translates to: (updated_at, id) < (:updated_at, :id)
    if cursor_updated_at is not None and cursor_id is not None:
        query = query.filter(
            tuple_(Product.updated_at, Product.id)
            < tuple_(cursor_updated_at, cursor_id)
        )

    # ── Ordering & limit ─────────────────────────────────────────────
    query = query.order_by(Product.updated_at.desc(), Product.id.desc())
    query = query.limit(limit)

    return query.all()
