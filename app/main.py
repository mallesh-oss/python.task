"""
FastAPI application entry point.

Sets up CORS, includes routers, and creates DB tables on startup
(for quick local development – in production use Alembic migrations).
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import os

from app.database import Base, engine
from app.routers import products

# ---------------------------------------------------------------------------
# Create all tables (safe no-op if they already exist)
# ---------------------------------------------------------------------------
Base.metadata.create_all(bind=engine)

# ---------------------------------------------------------------------------
# Application instance
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Product Catalog API",
    description=(
        "Browse ~200 000 products with cursor-based pagination, "
        "category filtering, and real-time consistency guarantees."
    ),
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# CORS – allow the bonus HTML UI (and any other frontend) to call the API
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(products.router, prefix="/api/v1")


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.get("/health", tags=["Health"])
def health_check():
    """Simple liveness probe."""
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Serve the bonus HTML UI
# ---------------------------------------------------------------------------
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", tags=["UI"])
    def serve_ui():
        """Serve the product browser UI."""
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))
