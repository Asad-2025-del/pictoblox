
import sys
import os
from datetime import datetime
import time

# Add current directory to path
sys.path.append(os.getcwd())

from database import SessionLocal, engine
import models
import crud
import schemas

# Create tables
models.Base.metadata.create_all(bind=engine)

def test_arduino_blocks():
    db = SessionLocal()
    try:
        print("Starting Arduino Blocks Verification...")
        
        # 1. Create/Get User
        user = crud.get_user_by_username(db, "test_user")
        if not user:
            user = crud.create_user(db, schemas.UserCreate(
                username="test_user", 
                email="test@example.com", 
                password="password123"
            ))
        print(f"User ID: {user.id}")
        
        # 2. Create/Get Hardware Device
        device = db.query(models.HardwareDevice).filter(models.HardwareDevice.device_name == "Arduino Uno").first()
        if not device:
            device = models.HardwareDevice(
                user_id=user.id,
                device_name="Arduino Uno",
                device_type="arduino",
                is_connected=True
            )
            db.add(device)
            db.commit()
            db.refresh(device)
        print(f"Device ID: {device.id}")
        
        # 3. Test Set Digital Pin
        print("Testing Set Digital Pin...")
        crud.update_arduino_pin_state(db, device.id, 13, 1.0, "OUTPUT")
        state = crud.get_arduino_pin_state(db, device.id, 13)
        assert state["value"] == 1.0
        assert state["mode"] == "OUTPUT"
        print("✅ Set Digital Pin Passed")
        
        # 4. Test Set PWM Pin
        print("Testing Set PWM Pin...")
        crud.update_arduino_pin_state(db, device.id, 3, 128.0, "PWM")
        state = crud.get_arduino_pin_state(db, device.id, 3)
        assert state["value"] == 128.0
        assert state["mode"] == "PWM"
        print("✅ Set PWM Pin Passed")
        
        # 5. Test Timer
        print("Testing Timer...")
        crud.reset_arduino_timer(db, device.id)
        time.sleep(1.1)
        timer_val = crud.get_arduino_timer(db, device.id)
        print(f"Timer Value: {timer_val}")
        assert timer_val >= 1.0
        print("✅ Timer Passed")
        
        print("\n🎉 All Verification Tests Passed!")
        
    except Exception as e:
        print(f"❌ Test Failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    test_arduino_blocks()
