from database import SessionLocal, init_db
from models import LibraryBackdrop

init_db()
db = SessionLocal()

backdrops = [
    LibraryBackdrop(
        name="Sunny Park",
        description="A sunny park backdrop",
        category="Outdoors",
        tags=["park", "nature", "sunny"],
        image_url="https://example.com/park.png",
        thumbnail_url="https://example.com/park_thumb.png",
        width=640,
        height=480,
        author="Admin",
        is_official=True
    ),
    LibraryBackdrop(
        name="Space Background",
        description="Outer space scene",
        category="Space",
        tags=["space", "stars", "galaxy"],
        image_url="https://example.com/space.png",
        thumbnail_url="https://example.com/space_thumb.png",
        width=640,
        height=480,
        author="Admin",
        is_official=True
    ),
    LibraryBackdrop(
        name="City Night",
        description="City skyline at night",
        category="Indoors",
        tags=["city", "night", "buildings"],
        image_url="https://example.com/city.png",
        thumbnail_url="https://example.com/city_thumb.png",
        width=640,
        height=480,
        author="Admin",
        is_official=True
    )
]

for b in backdrops:
    db.add(b)

db.commit()
print("✅ Backdrops seeded!")

# Check backdrops
backdrops_in_db = db.query(LibraryBackdrop).all()
print(f"Total backdrops: {len(backdrops_in_db)}")
for b in backdrops_in_db:
    print(b.id, b.name, b.category)
    
db.close()
