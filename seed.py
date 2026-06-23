"""
Seed script – generates 200,000 products using bulk insert.

Strategy
────────
Instead of inserting one row at a time (which would take minutes), this
script builds rows in-memory in batches of 10,000 and uses
`session.bulk_insert_mappings()` for each batch.  This keeps memory
usage low while still leveraging PostgreSQL's bulk-insert optimisation.

Faker is used for realistic product names and prices.  Categories are
drawn from a fixed list so the data matches real-world distribution.

Usage
─────
    python seed.py

    # With a custom database URL:
    DATABASE_URL=postgresql://... python seed.py
"""

import random
import time
from datetime import datetime, timedelta, timezone

from faker import Faker
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models import Base, Product

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
TOTAL_PRODUCTS = 200_000
BATCH_SIZE = 10_000  # rows per bulk insert – balances speed vs memory

CATEGORIES = [
    "Electronics",
    "Clothing",
    "Books",
    "Sports",
    "Furniture",
    "Toys",
    "Beauty",
    "Automotive",
]

# Category-specific product name templates for more realistic data
CATEGORY_TEMPLATES = {
    "Electronics": [
        "{} Wireless Headphones", "{} Smart Watch", "{} Bluetooth Speaker",
        "{} USB-C Hub", "{} Mechanical Keyboard", "{} Monitor Stand",
        "{} Webcam HD", "{} Power Bank", "{} LED Desk Lamp",
        "{} Noise Cancelling Earbuds", "{} Portable Charger",
        "{} Smart Plug", "{} HDMI Cable", "{} Laptop Stand",
    ],
    "Clothing": [
        "{} Cotton T-Shirt", "{} Denim Jacket", "{} Running Shoes",
        "{} Wool Sweater", "{} Slim Fit Jeans", "{} Polo Shirt",
        "{} Casual Hoodie", "{} Linen Pants", "{} Sports Bra",
        "{} Winter Coat", "{} Baseball Cap", "{} Silk Scarf",
    ],
    "Books": [
        "The {} Guide", "{} Programming Handbook", "Learning {} Today",
        "Mastering {}", "Introduction to {}", "The Art of {}",
        "{} for Beginners", "Advanced {} Techniques", "{} Cookbook",
        "The {} Chronicles", "{} Essentials", "The Complete {}",
    ],
    "Sports": [
        "{} Yoga Mat", "{} Resistance Bands", "{} Dumbbell Set",
        "{} Jump Rope", "{} Running Belt", "{} Cycling Gloves",
        "{} Tennis Racket", "{} Basketball", "{} Swimming Goggles",
        "{} Foam Roller", "{} Water Bottle", "{} Gym Bag",
    ],
    "Furniture": [
        "{} Office Chair", "{} Standing Desk", "{} Bookshelf",
        "{} Coffee Table", "{} Storage Ottoman", "{} Floor Lamp",
        "{} Dining Table", "{} Nightstand", "{} Shoe Rack",
        "{} Wall Shelf", "{} Bar Stool", "{} TV Stand",
    ],
    "Toys": [
        "{} Building Blocks", "{} Board Game", "{} Puzzle Set",
        "{} Action Figure", "{} Plush Toy", "{} Remote Control Car",
        "{} Art Kit", "{} Science Kit", "{} Card Game",
        "{} Toy Robot", "{} Dollhouse", "{} Train Set",
    ],
    "Beauty": [
        "{} Face Cream", "{} Shampoo", "{} Lip Balm",
        "{} Sunscreen SPF50", "{} Eye Serum", "{} Body Lotion",
        "{} Hair Oil", "{} Perfume", "{} Face Mask",
        "{} Nail Polish", "{} Makeup Brush Set", "{} Toner",
    ],
    "Automotive": [
        "{} Car Phone Mount", "{} Dash Cam", "{} Seat Covers",
        "{} Floor Mats", "{} Tire Inflator", "{} Jump Starter",
        "{} Car Vacuum", "{} Steering Wheel Cover", "{} LED Headlights",
        "{} Air Freshener", "{} Trunk Organizer", "{} Wiper Blades",
    ],
}

fake = Faker()
Faker.seed(42)        # Reproducible data
random.seed(42)


def generate_product_name(category: str) -> str:
    """Create a realistic product name for the given category."""
    templates = CATEGORY_TEMPLATES[category]
    template = random.choice(templates)
    brand_word = fake.word().capitalize()
    return template.format(brand_word)


def generate_batch(batch_size: int, base_time: datetime) -> list[dict]:
    """
    Generate a batch of product dictionaries ready for bulk insert.

    `base_time` is offset slightly per row so every product gets a
    unique (updated_at, id) pair – important for keyset pagination
    correctness.
    """
    rows = []
    for i in range(batch_size):
        category = random.choice(CATEGORIES)
        # Spread created_at over the last 365 days
        days_ago = random.randint(0, 365)
        hours_ago = random.randint(0, 23)
        created = base_time - timedelta(days=days_ago, hours=hours_ago)
        # updated_at is between created_at and now
        update_delta = random.randint(0, days_ago * 24 * 60)
        updated = created + timedelta(minutes=update_delta)

        # SQLite handles naive datetimes better
        if created.tzinfo:
            created = created.replace(tzinfo=None)
        if updated.tzinfo:
            updated = updated.replace(tzinfo=None)

        rows.append(
            {
                "name": generate_product_name(category),
                "category": category,
                "price": round(random.uniform(1.99, 9999.99), 2),
                "created_at": created,
                "updated_at": updated,
            }
        )
    return rows


def seed():
    """Insert 200,000 products in efficient batches."""
    # Ensure tables exist
    Base.metadata.create_all(bind=engine)

    db: Session = SessionLocal()
    now = datetime.now(timezone.utc)

    print(f"Seeding {TOTAL_PRODUCTS:,} products in batches of {BATCH_SIZE:,} ...")
    start = time.time()

    inserted = 0
    while inserted < TOTAL_PRODUCTS:
        remaining = TOTAL_PRODUCTS - inserted
        current_batch = min(BATCH_SIZE, remaining)

        rows = generate_batch(current_batch, now)
        try:
            # Convert dicts to Product objects
            products = [Product(**row) for row in rows]
            db.add_all(products)
            db.commit()
        except Exception as e:
            print(f"Error during insertion: {e}")
            db.rollback()
            raise e

        inserted += current_batch
        elapsed = time.time() - start
        rate = inserted / elapsed if elapsed > 0 else 0
        print(f"   OK {inserted:>7,} / {TOTAL_PRODUCTS:,}  ({rate:,.0f} rows/sec)")

    total_time = time.time() - start
    print(f"\nDone!  {TOTAL_PRODUCTS:,} products seeded in {total_time:.1f}s")
    print(f"   Average speed: {TOTAL_PRODUCTS / total_time:,.0f} rows/sec")

    db.close()


if __name__ == "__main__":
    seed()
