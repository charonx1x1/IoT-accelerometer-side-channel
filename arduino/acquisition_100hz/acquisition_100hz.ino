// Acquisition à 100 Hz (premières expériences, montage centré).
// Envoie en continu x,y,z en g, moins la moyenne mesurée au repos au démarrage.
// Les mesures sont lues et enregistrées par src/capture.py.

#include <Arduino_BMI270_BMM150.h>

float baseX = 0, baseY = 0, baseZ = 0;

void setup() {
  Serial.begin(115200);

  if (!IMU.begin()) {
    while (1);
  }

  // moyenne sur 150 mesures, carte immobile
  const int N = 150;
  int count = 0;

  while (count < N) {
    if (IMU.accelerationAvailable()) {
      float x, y, z;
      IMU.readAcceleration(x, y, z);

      baseX += x;
      baseY += y;
      baseZ += z;
      count++;
    }
  }

  baseX /= N;
  baseY /= N;
  baseZ /= N;
}

void loop() {
  float x, y, z;

  if (IMU.accelerationAvailable()) {
    IMU.readAcceleration(x, y, z);

    Serial.print(x - baseX, 5);
    Serial.print(",");
    Serial.print(y - baseY, 5);
    Serial.print(",");
    Serial.println(z - baseZ, 5);
  }
}
