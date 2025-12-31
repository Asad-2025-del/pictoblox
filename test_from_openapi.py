import serial
import time

COM_PORT = "COM5"   # Update if different
BAUD_RATE = 9600

try:
    # Open serial connection
    with serial.Serial(COM_PORT, BAUD_RATE, timeout=5) as arduino:
        print(f"[SUCCESS] Connected to Arduino on {COM_PORT}")

        # Blink the onboard LED on pin 13 three times
        for i in range(3):
            cmd_high = "D13:HIGH\n"
            cmd_low = "D13:LOW\n"
            arduino.write(cmd_high.encode())
            print("LED ON")
            time.sleep(1)
            arduino.write(cmd_low.encode())
            print("LED OFF")
            time.sleep(1)

except PermissionError:
    print(f"[ERROR] Access denied. Make sure COM5 is not in use and try running as Administrator.")
except serial.SerialException as e:
    print(f"[ERROR] Serial Exception: {e}")
except Exception as e:
    print(f"[ERROR] Could not connect to Arduino: {e}")
