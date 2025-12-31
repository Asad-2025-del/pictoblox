# seed_library_sprites.py

from sqlalchemy.orm import Session
from database import SessionLocal, init_db
import models

# Initialize database (creates tables if they don't exist)
init_db()

# Start a session
db: Session = SessionLocal()

# Sample library sprites to insert
sample_sprites = [
    {
        "name": "Cat",
        "description": "A cute cat sprite",
        "category": "Animals",
        "is_official": True
    },
    {
        "name": "Dog",
        "description": "A friendly dog sprite",
        "category": "Animals",
        "is_official": True
    },
    {
        "name": "Car",
        "description": "A fast car sprite",
        "category": "Vehicles",
        "is_official": True
    },
]

# Insert sample sprites
for sprite_data in sample_sprites:
    sprite = models.LibrarySprite(**sprite_data)
    db.add(sprite)

# Commit changes
db.commit()
print(f"{len(sample_sprites)} library sprites added.")

# Close session
db.close()
