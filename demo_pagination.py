import requests
from datetime import datetime
from app.database import SessionLocal
from app.models import Product

def test_pagination_resilience():
    print("========= CURSOR PAGINATION DEMO =========")
    
    db = SessionLocal()
    
    # 1. Determine exactly what the first 40 items are right now
    initial_items = db.query(Product).order_by(Product.updated_at.desc(), Product.id.desc()).limit(40).all()
    page1_expected = initial_items[0:20]
    page2_expected = initial_items[20:40]
    
    print("\n1. USER LOADS PAGE 1")
    res1 = requests.get("http://localhost:8000/api/v1/products?limit=20").json()
    page1_actual = [p['id'] for p in res1['items']]
    cursor = res1['next_cursor']
    print(f"-> Page 1 IDs requested via API: {page1_actual[:5]} ... {page1_actual[-5:]}")
    
    
    print("\n2. MEANWHILE... 100 ITEMS CHANGE IN THE DATABASE")
    print("-> 50 New products are added.")
    print("-> 50 Super old products are modified (which updates their 'updated_at' timestamp).")
    
    # Insert 50 new items
    new_products = [
        Product(name=f"Live Addition {i}", category="Electronics", price=9.99)
        for i in range(50)
    ]
    db.add_all(new_products)
    
    # Update 50 old items so they jump to the top of the "recently updated" list
    # We grab 50 items from the very bottom (oldest)
    oldest_items = db.query(Product).order_by(Product.updated_at.asc(), Product.id.asc()).limit(50).all()
    for p in oldest_items:
        p.price += 1  # This triggers the 'updated_at' ON UPDATE trigger
    
    db.commit()
    print("-> Data changes committed. The absolute position (OFFSET) of page 2 has now shifted by 100 rows!")
    
    
    print("\n3. USER SCROLLS DOWN AND LOADS PAGE 2")
    # Fetch page 2 via API using the old cursor
    res2 = requests.get(f"http://localhost:8000/api/v1/products?limit=20&cursor={cursor}").json()
    page2_actual = [p['id'] for p in res2['items']]
    print(f"-> Page 2 IDs requested via API (using cursor): {page2_actual[:5]} ... {page2_actual[-5:]}")
    
    # Verify
    page2_expected_ids = [p.id for p in page2_expected]
    
    if page2_actual == page2_expected_ids:
        print("\nSUCCESS: Cursor Pagination Worked Perfectly!")
        print("Even though 100 rows were inserted/moved to the top of the feed, the user saw")
        print("the exact 20 items they were supposed to see next. No duplicates, no missed items.")
    else:
        print("\nFAILED: The items shifted.")
        print(f"Expected: {page2_expected_ids}")
        print(f"Got:      {page2_actual}")

if __name__ == "__main__":
    test_pagination_resilience()
