# seed_sprites.py
from app.database import SessionLocal
from app.models import LibrarySprite

db = SessionLocal()

# Example sprite
sprite = LibrarySprite(
    name="Cute Cat",
    description="A small cat sprite for testing",
    category="Animals"
)

db.add(sprite)
db.commit()
print("Inserted test sprite!")
