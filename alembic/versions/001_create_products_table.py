"""create products table

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Create the products table with composite indexes for cursor-based pagination.

    SQL equivalent:
    ───────────────

    CREATE TABLE products (
        id        BIGSERIAL PRIMARY KEY,
        name      VARCHAR(255) NOT NULL,
        category  VARCHAR(100) NOT NULL,
        price     NUMERIC(10, 2) NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    -- Index for default pagination (ORDER BY updated_at DESC, id DESC)
    CREATE INDEX ix_products_updated_at_id
        ON products (updated_at DESC, id DESC);

    -- Index for filtered pagination (WHERE category = ? ORDER BY ...)
    CREATE INDEX ix_products_category_updated_at_id
        ON products (category, updated_at DESC, id DESC);

    -- Index for filtering by category alone
    CREATE INDEX ix_products_category
        ON products (category);
    """

    op.create_table(
        "products",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column(
            "price",
            sa.Numeric(precision=10, scale=2),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    # Composite index for default cursor pagination
    op.create_index(
        "ix_products_updated_at_id",
        "products",
        [sa.text("updated_at DESC"), sa.text("id DESC")],
    )

    # Composite index for category-filtered cursor pagination
    op.create_index(
        "ix_products_category_updated_at_id",
        "products",
        ["category", sa.text("updated_at DESC"), sa.text("id DESC")],
    )

    # Simple index on category for standalone filters
    op.create_index("ix_products_category", "products", ["category"])


def downgrade() -> None:
    op.drop_index("ix_products_category", table_name="products")
    op.drop_index("ix_products_category_updated_at_id", table_name="products")
    op.drop_index("ix_products_updated_at_id", table_name="products")
    op.drop_table("products")
