
import csv
import time
from pathlib import Path
import serial

PORT = "COM3"
DURATION = 30
OUTPUT = Path("data/pilote_4_zones_session_11.csv")

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

count = 0

with serial.Serial(PORT, 115200, timeout=1) as arduino:
    time.sleep(2)
    arduino.reset_input_buffer()
    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["t_s", "x_g", "y_g", "z_g"])

        start = time.perf_counter()

        while time.perf_counter() - start < DURATION:
            line = arduino.readline().decode(
                "utf-8", errors="ignore"
            ).strip()

            try:
                x, y, z = map(float, line.split(","))
            except ValueError:
                continue

            t = time.perf_counter() - start
            writer.writerow([t, x, y, z])
            count += 1

print(f"{count} mesures enregistrées dans {OUTPUT}")
