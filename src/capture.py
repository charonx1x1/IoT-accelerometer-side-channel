"""
Enregistrement à 100 Hz avec le sketch acquisition_100hz.ino (premières expériences).

La carte envoie x,y,z en continu ; chaque ligne reçue est écrite dans un CSV t_s,x_g,y_g,z_g,
avec le temps mesuré côté PC.

Exemple :
  python src/capture.py --port COM3 --sortie data/pilote_4_zones_session_1.csv --duree 30
"""

import argparse
import csv
import time
from pathlib import Path

import serial


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", required=True, help="ex : COM3 ou /dev/ttyACM0")
    p.add_argument("--sortie", required=True, help="ex : data/pilote_4_zones_session_1.csv")
    p.add_argument("--duree", type=float, default=30.0)
    args = p.parse_args()

    sortie = Path(args.sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    count = 0

    with serial.Serial(args.port, 115200, timeout=1) as arduino:
        time.sleep(2)
        arduino.reset_input_buffer()
        with sortie.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["t_s", "x_g", "y_g", "z_g"])

            start = time.perf_counter()

            while time.perf_counter() - start < args.duree:
                line = arduino.readline().decode("utf-8", errors="ignore").strip()

                try:
                    x, y, z = map(float, line.split(","))
                except ValueError:
                    continue

                t = time.perf_counter() - start
                writer.writerow([t, x, y, z])
                count += 1

    print(f"{count} mesures enregistrées dans {sortie}")


if __name__ == "__main__":
    main()
