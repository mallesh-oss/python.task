"""
SQLAlchemy ORM models for the product catalog.

Indexes are defined here to guarantee fast cursor-based pagination and
category filtering.  The composite indexes match the ORDER BY clause
(updated_at DESC, id DESC) so PostgreSQL can satisfy both the sort and
the cursor seek-condition using a single backward index scan.
"""

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    func,
)

from app.database import Base


class Product(Base):
    __tablename__ = "products"

    # Primary key – Integer with autoincrement for SQLite compatibility
    id = Column(Integer, primary_key=True, autoincrement=True)

    name = Column(String(255), nullable=False)
    category = Column(String(100), nullable=False, index=True)
    price = Column(Numeric(10, 2), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # ------------------------------------------------------------------
    # Indexes for cursor-based (keyset) pagination
    # ------------------------------------------------------------------
    #
    # 1) General pagination: ORDER BY updated_at DESC, id DESC
    #    This index covers the default product listing without filters.
    #
    # 2) Category + pagination: WHERE category = ? ORDER BY updated_at DESC, id DESC
    #    This composite index lets PostgreSQL satisfy both the filter and
    #    the sort in a single index scan – no filesort needed.
    # ------------------------------------------------------------------
    __table_args__ = (
        Index(
            "ix_products_updated_at_id",
            "updated_at",
            "id",
        ),
        Index(
            "ix_products_category_updated_at_id",
            "category",
            "updated_at",
            "id",
        ),
    )

    def __repr__(self) -> str:
        return f"<Product(id={self.id}, name='{self.name}', category='{self.category}')>"
