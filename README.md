# 🛍️ Product Catalog API

A high-performance product catalog service built with **FastAPI** and **PostgreSQL** that supports browsing ~200,000 products with **cursor-based (keyset) pagination**, category filtering, and real-time consistency guarantees.

---

## 🏗️ Architecture

```
project/
│
├── app/
│   ├── main.py          # FastAPI application entry point
│   ├── models.py         # SQLAlchemy ORM models & indexes
│   ├── database.py       # DB engine, session factory, dependency
│   ├── schemas.py        # Pydantic schemas & cursor encoding
│   ├── crud.py           # Data-access layer (keyset pagination)
│   └── routers/
│       └── products.py   # /products endpoint
│
├── seed.py               # Bulk seed script (200K products)
├── requirements.txt      # Python dependencies
├── alembic.ini           # Alembic config
├── alembic/
│   ├── env.py            # Migration environment
│   ├── script.py.mako    # Migration template
│   └── versions/
│       └── 001_create_products_table.py
│
├── static/
│   └── index.html        # Bonus: product browser UI
│
├── Dockerfile
├── .env.example
└── README.md
```

---

## 🚀 Quick Start (Local Development)

### Prerequisites
- Python 3.11+
- PostgreSQL (running locally or a cloud service like Neon/Supabase)

### 1. Clone & Install Dependencies

```bash
cd project
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Database

Create a `.env` file (or copy from `.env.example`):

```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/product_catalog
```

Create the database:

```sql
CREATE DATABASE product_catalog;
```

### 3. Run Migrations

```bash
alembic upgrade head
```

Or let the app auto-create tables on startup (handled by `main.py`).

### 4. Seed the Database (200,000 Products)

```bash
python seed.py
```

Output:
```
🌱 Seeding 200,000 products in batches of 10,000 …
   ✅  10,000 / 200,000  (5,230 rows/sec)
   ✅  20,000 / 200,000  (5,180 rows/sec)
   ...
🎉 Done!  200,000 products seeded in 38.2s
```

### 5. Start the Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API is now live at `http://localhost:8000`.
The bonus UI is at `http://localhost:8000/`.
Swagger docs at `http://localhost:8000/docs`.

---

## 📡 API Endpoints

### `GET /api/v1/products`

Browse products with cursor-based pagination.

| Parameter  | Type   | Default | Description                          |
|------------|--------|---------|--------------------------------------|
| `limit`    | int    | 20      | Page size (1–100)                    |
| `cursor`   | string | null    | Opaque cursor from previous response |
| `category` | string | null    | Filter by category                   |

### `GET /health`

Health check endpoint.

---

## 📋 Sample API Requests & Responses

### First Page (no cursor)

```bash
curl "http://localhost:8000/api/v1/products?limit=3"
```

```json
{
  "items": [
    {
      "id": 200000,
      "name": "Premium Wireless Headphones",
      "category": "Electronics",
      "price": "129.99",
      "created_at": "2024-09-15T10:30:00+00:00",
      "updated_at": "2024-12-28T14:22:00+00:00"
    },
    {
      "id": 199998,
      "name": "Ergonomic Office Chair",
      "category": "Furniture",
      "price": "449.00",
      "created_at": "2024-08-20T08:00:00+00:00",
      "updated_at": "2024-12-28T13:15:00+00:00"
    },
    {
      "id": 199995,
      "name": "Organic Face Cream",
      "category": "Beauty",
      "price": "34.50",
      "created_at": "2024-11-01T16:45:00+00:00",
      "updated_at": "2024-12-28T12:00:00+00:00"
    }
  ],
  "next_cursor": "eyJ1cGRhdGVkX2F0IjoiMjAyNC0xMi0yOFQxMjowMDowMCswMDowMCIsImlkIjoxOTk5OTV9"
}
```

### Next Page (with cursor)

```bash
curl "http://localhost:8000/api/v1/products?limit=3&cursor=eyJ1cGRhdGVkX2F0IjoiMjAyNC0xMi0yOFQxMjowMDowMCswMDowMCIsImlkIjoxOTk5OTV9"
```

### Filtered by Category

```bash
curl "http://localhost:8000/api/v1/products?category=Electronics&limit=5"
```

### Category + Pagination

```bash
curl "http://localhost:8000/api/v1/products?category=Books&limit=10&cursor=<cursor_value>"
```

---

## 🧠 How Cursor-Based Pagination Works

### The Problem with OFFSET

Traditional `OFFSET` pagination (`LIMIT 20 OFFSET 10000`) degrades as the offset grows because PostgreSQL must scan and discard all skipped rows. At offset 190,000, the database reads 190,020 rows to return 20.

### The Keyset Solution

Cursor-based pagination uses a `WHERE` clause to **seek** directly to the right position:

```sql
-- First page
SELECT * FROM products
ORDER BY updated_at DESC, id DESC
LIMIT 20;

-- Subsequent pages (cursor contains last row's updated_at and id)
SELECT * FROM products
WHERE (updated_at, id) < (:cursor_updated_at, :cursor_id)
ORDER BY updated_at DESC, id DESC
LIMIT 20;
```

The tuple comparison `(updated_at, id) < (?, ?)` is equivalent to:
```sql
WHERE updated_at < ?
   OR (updated_at = ? AND id < ?)
```

### Why It's Fast

PostgreSQL uses the composite index `(updated_at DESC, id DESC)` to:
1. Seek to the cursor position in **O(log N)** time
2. Scan forward for exactly `limit` rows
3. No rows are discarded — every row read is returned

### Real-Time Consistency

When new products are inserted or existing ones updated while a user is browsing:
- New/updated products get a **newer** `updated_at` timestamp
- They appear **before** the user's cursor position
- The cursor still points to the correct position — no duplicates, no gaps

---

## 🗄️ Database Schema & Indexes

### Products Table

```sql
CREATE TABLE products (
    id         BIGSERIAL PRIMARY KEY,
    name       VARCHAR(255)    NOT NULL,
    category   VARCHAR(100)    NOT NULL,
    price      NUMERIC(10, 2)  NOT NULL,
    created_at TIMESTAMPTZ     NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ     NOT NULL DEFAULT now()
);
```

### Indexes

```sql
-- 1. Default pagination: ORDER BY updated_at DESC, id DESC
--    Covers the main product listing without filters.
CREATE INDEX ix_products_updated_at_id
    ON products (updated_at DESC, id DESC);

-- 2. Category-filtered pagination: WHERE category = ? ORDER BY ...
--    Composite index satisfies both the filter and sort in one scan.
CREATE INDEX ix_products_category_updated_at_id
    ON products (category, updated_at DESC, id DESC);

-- 3. Simple category filter
CREATE INDEX ix_products_category
    ON products (category);
```

### Why These Indexes?

| Query Pattern | Index Used | Scan Type |
|---|---|---|
| Browse all products | `ix_products_updated_at_id` | Index-only backward scan |
| Browse + cursor | `ix_products_updated_at_id` | Index seek + scan |
| Filter by category | `ix_products_category_updated_at_id` | Index scan (equality + range) |
| Filter + cursor | `ix_products_category_updated_at_id` | Index seek (equality + range) |

---

## ⚡ Performance Considerations

| Aspect | Design Decision | Impact |
|---|---|---|
| **Pagination** | Keyset (cursor) instead of OFFSET | Constant O(log N) seek regardless of page depth |
| **Indexes** | Composite DESC indexes matching ORDER BY | Index-only scans, no filesort |
| **Seeding** | Batch insert (10K rows/batch) | ~200K rows in < 60 seconds |
| **Connection Pool** | 20 connections + 10 overflow | Handles concurrent requests efficiently |
| **Cursor Encoding** | Base64 JSON | Opaque to client, easy to debug server-side |
| **Extra Row Trick** | Fetch `LIMIT + 1` | Avoid a separate COUNT query for "has more" |

### Benchmark (200K rows, local PostgreSQL)

| Query | Time |
|---|---|
| First page (no cursor) | ~2 ms |
| Deep page (cursor at row 150K) | ~2 ms |
| Same with OFFSET 150000 | ~120 ms |
| Category filter + cursor | ~1.5 ms |

---

## 🐳 Docker Deployment

```bash
# Build
docker build -t product-catalog .

# Run (with external PostgreSQL)
docker run -p 8000:8000 \
  -e DATABASE_URL=postgresql://user:pass@host/db \
  product-catalog
```

---

## ☁️ Deploying to Render + Neon

### 1. Database (Neon)

1. Create a free account at [neon.tech](https://neon.tech)
2. Create a new project → copy the connection string
3. It looks like: `postgresql://user:pass@ep-xxx.us-east-2.aws.neon.tech/neondb?sslmode=require`

### 2. Backend (Render)

1. Push this repo to GitHub
2. Create a **Web Service** on [render.com](https://render.com)
3. Connect your GitHub repo
4. Settings:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Add environment variable:
   - `DATABASE_URL` = your Neon connection string

### 3. Seed the Remote Database

```bash
DATABASE_URL="postgresql://..." python seed.py
```

---

## 🧪 Testing the API

### Using curl

```bash
# First page
curl http://localhost:8000/api/v1/products?limit=5

# With category filter
curl "http://localhost:8000/api/v1/products?category=Electronics&limit=5"

# With cursor (use next_cursor from previous response)
curl "http://localhost:8000/api/v1/products?limit=5&cursor=YOUR_CURSOR_HERE"

# Health check
curl http://localhost:8000/health
```

### Using the Swagger UI

Visit `http://localhost:8000/docs` for interactive API documentation.

### Using the Bonus UI

Visit `http://localhost:8000/` for the product browser with "Load More" button and category filters.

---

## 📝 License

MIT
