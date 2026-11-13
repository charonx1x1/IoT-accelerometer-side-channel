/*
  Projet IoT & IA - Localisation de frappes par vibrations
  Acquisition à haute fréquence (800 Hz) avec l'accéléromètre BMI270 de la Nano 33 BLE Rev2

  Pourquoi ce sketch ?
  La bibliothèque Arduino_BMI270_BMM150 règle l'accéléromètre à 100 Hz, avec un filtre
  interne étroit (OSR2). Une frappe ne dure alors que 2 à 3 échantillons.
  Ce sketch :
    1. initialise le capteur avec la bibliothèque officielle (chargement de la config Bosch) ;
    2. réécrit ensuite le registre ACC_CONF (0x40) pour passer à 800 Hz, filtre "normal" ;
    3. passe le bus I2C interne (Wire1) à 400 kHz ;
    4. enregistre la session dans la RAM (aucun envoi pendant la mesure : pas de perte
       d'échantillons à cause du port série) ;
    5. envoie ensuite tout au PC, au même format CSV que vos sessions : t_s,x_g,y_g,z_g

  Utilisation : avec le script enregistrer_session.py (recommandé), ou dans le moniteur série
  en envoyant "s25" (enregistre 25 s).

  Les axes sont remis dans le même repère que la bibliothèque (x = -y brut, y = -x brut),
  pour rester comparables à vos anciennes données.
*/

#include "Arduino_BMI270_BMM150.h"
#include <Wire.h>

// ---------------- Réglages ----------------
const uint8_t ODR_CODE = 0x0B;   // 0x08 = 100 Hz | 0x09 = 200 | 0x0A = 400 | 0x0B = 800 | 0x0C = 1600
const uint8_t BWP      = 0x02;   // 0x02 = "normal" (bande passante la plus large) ; la bibliothèque met 0x01
const uint8_t PERF     = 1;      // mode performance (comme la bibliothèque)
const uint32_t MAX_ECH = 20000;  // 20000 x 3 x 2 octets = 120 Ko de RAM -> 25 s à 800 Hz
// ------------------------------------------

const uint8_t ADR          = 0x68;  // adresse I2C du BMI270
const uint8_t REG_ERR      = 0x02;
const uint8_t REG_STATUS   = 0x03;  // bit 7 = nouvelle donnée accéléromètre disponible
const uint8_t REG_ACC      = 0x0C;  // ACC_X_LSB ... ACC_Z_MSB (6 octets)
const uint8_t REG_ACC_CONF = 0x40;
const float   LSB_PAR_G    = 8192.0;  // plage ±4 g (réglée par la bibliothèque)

int16_t tampon[MAX_ECH][3];

void ecrireReg(uint8_t reg, uint8_t val) {
  Wire1.beginTransmission(ADR);
  Wire1.write(reg);
  Wire1.write(val);
  Wire1.endTransmission();
}

uint8_t lireReg(uint8_t reg) {
  Wire1.beginTransmission(ADR);
  Wire1.write(reg);
  Wire1.endTransmission(false);
  Wire1.requestFrom(ADR, (uint8_t)1);
  return Wire1.available() ? Wire1.read() : 0;
}

bool lireAcc(int16_t &rx, int16_t &ry, int16_t &rz) {
  Wire1.beginTransmission(ADR);
  Wire1.write(REG_ACC);
  if (Wire1.endTransmission(false) != 0) return false;
  if (Wire1.requestFrom(ADR, (uint8_t)6) != 6) return false;
  uint8_t b[6];
  for (int i = 0; i < 6; i++) b[i] = Wire1.read();
  rx = (int16_t)(b[0] | (b[1] << 8));
  ry = (int16_t)(b[2] | (b[3] << 8));
  rz = (int16_t)(b[4] | (b[5] << 8));
  return true;
}

float frequenceNominale() {
  return (1 << ODR_CODE) * 0.390625;  // 0x0B -> 800 Hz
}

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.begin(115200);
  while (!Serial);

  if (!IMU.begin()) {
    Serial.println("# ERREUR : impossible d'initialiser l'IMU");
    while (1);
  }
  Wire1.setClock(400000);

  uint8_t conf = (PERF << 7) | (BWP << 4) | ODR_CODE;
  ecrireReg(REG_ACC_CONF, conf);
  delay(20);

  Serial.print("# ACC_CONF ecrit = 0x"); Serial.print(conf, HEX);
  Serial.print(" | relu = 0x"); Serial.println(lireReg(REG_ACC_CONF), HEX);
  Serial.print("# ERR_REG = 0x"); Serial.print(lireReg(REG_ERR), HEX);
  Serial.println(" (doit valoir 0x0)");
  Serial.print("# Frequence nominale = "); Serial.print(frequenceNominale()); Serial.println(" Hz");
  Serial.print("# Duree max = "); Serial.print(MAX_ECH / frequenceNominale(), 1); Serial.println(" s");
  Serial.println("# Pret. Envoyer s<duree en s>, ex : s25");
}

void enregistrer(float duree) {
  uint32_t n = (uint32_t)(duree * frequenceNominale());
  if (n > MAX_ECH) n = MAX_ECH;
  if (n < 2) n = 2;

  // On vide une éventuelle donnée en attente
  int16_t rx, ry, rz;
  lireAcc(rx, ry, rz);

  digitalWrite(LED_BUILTIN, HIGH);
  Serial.println("# GO");
  Serial.flush();

  uint32_t i = 0, erreurs = 0;
  uint32_t t0 = micros();
  while (i < n) {
    if (lireReg(REG_STATUS) & 0x80) {
      if (lireAcc(rx, ry, rz)) {
        tampon[i][0] = rx; tampon[i][1] = ry; tampon[i][2] = rz;
        i++;
      } else {
        erreurs++;
      }
    }
  }
  uint32_t t1 = micros();
  digitalWrite(LED_BUILTIN, LOW);

  float fs = (n - 1) * 1e6 / (float)(t1 - t0);

  Serial.println("t_s,x_g,y_g,z_g");
  for (uint32_t k = 0; k < n; k++) {
    float x = -tampon[k][1] / LSB_PAR_G;   // même repère que la bibliothèque
    float y = -tampon[k][0] / LSB_PAR_G;
    float z =  tampon[k][2] / LSB_PAR_G;
    Serial.print(k / fs, 6); Serial.print(',');
    Serial.print(x, 5);      Serial.print(',');
    Serial.print(y, 5);      Serial.print(',');
    Serial.println(z, 5);
  }
  Serial.print("# FIN fs_mesuree="); Serial.print(fs, 1);
  Serial.print(" erreurs_i2c="); Serial.println(erreurs);
  if (fs < 0.95 * frequenceNominale()) {
    Serial.println("# ATTENTION : frequence mesuree inferieure a la nominale (echantillons manques)");
  }
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd == "p") {                       // "ping" : la carte est libre
      Serial.println("# Pret");
    } else if (cmd.startsWith("s")) {
      float duree = cmd.substring(1).toFloat();
      if (duree <= 0) duree = 25;
      enregistrer(duree);
      Serial.println("# Pret. Envoyer s<duree en s>, ex : s25");
    }
  }
}
