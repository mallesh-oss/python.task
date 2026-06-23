"""
Database connection and session management.

Uses SQLAlchemy async-compatible engine with a session factory.
The DATABASE_URL is read from environment variables (or .env file).
"""

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "sqlite:///./product_catalog.db",
)

# ---------------------------------------------------------------------------
# Engine & session
# ---------------------------------------------------------------------------
# SQLite and PostgreSQL need different engine options
connect_args = {}
engine_kwargs = {}

if DATABASE_URL.startswith("sqlite"):
    # SQLite requires this for FastAPI's threaded request handling
    connect_args = {"check_same_thread": False}
else:
    # PostgreSQL pool settings
    engine_kwargs = {
        "pool_size": 20,
        "max_overflow": 10,
        "pool_pre_ping": True,
    }

engine = create_engine(DATABASE_URL, connect_args=connect_args, **engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# ---------------------------------------------------------------------------
# Declarative base for ORM models
# ---------------------------------------------------------------------------
Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a database session and closes it after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
