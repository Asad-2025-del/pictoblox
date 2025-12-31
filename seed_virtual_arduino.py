from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import models

# ✅ Update your DATABASE_URL
DATABASE_URL = "postgresql://postgres.autrofcnscovpjtkyibr:wb002119232n@aws-1-ap-southeast-1.pooler.supabase.com:6543/postgres?sslmode=require"

# Create engine and session
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def seed_virtual_arduino():
    db = SessionLocal()
    try:
        USER_ID = 1

        # Check if device already exists
        exists = db.query(models.HardwareDevice).filter(
            models.HardwareDevice.device_name == "Virtual Arduino Uno",
            models.HardwareDevice.user_id == USER_ID
        ).first()

        if exists:
            print("✅ Virtual Arduino already exists")
            return

        # Create new device
        device = models.HardwareDevice(
            user_id=USER_ID,
            device_name="Virtual Arduino Uno",
            device_type="arduino",
            serial_number="VIRTUAL-001",
            port="VIRTUAL",
            baud_rate=9600,
            firmware_version="1.0.0",
            is_connected=False,
            capabilities={
                "digital_pins": 14,
                "analog_pins": 6,
                "pwm_pins": [3, 5, 6, 9, 10, 11],
                "supports_tone": True
            },
            pin_state={},
            last_connected_at=None
        )

        db.add(device)
        db.commit()
        db.refresh(device)
        print("✅ Virtual Arduino seeded successfully")
    except Exception as e:
        print("❌ Error:", e)
    finally:
        db.close()

if __name__ == "__main__":
    # Quick test DB connection
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1"))
        print(result.fetchone(), "Connection to the database was successful.")

    # Seed the device
    seed_virtual_arduino()