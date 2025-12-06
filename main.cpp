#include <Wire.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include "SparkFun_VL53L5CX_Library.h"

// --- Configuration WiFi ---
const char* ssid = "mibanaka";
const char* password = "mitsiky22";
const char* serverUrl = "http://10.21.125.85:8000/lidar";

// --- Capteur VL53L5CX ---
SparkFun_VL53L5CX myImager;
VL53L5CX_ResultsData measurementData;

// --- Paramètres ---
const float height_m = 4.0;
const float angle_offset = 60.0;

void setup() {
  Serial.begin(115200);
  delay(300);

  // Init I2C
  Wire.begin(21, 22); // SDA=21, SCL=22
  Wire.setClock(400000);

  Serial.println("Initialisation VL53L5CX...");
  if (!myImager.begin()) {
    Serial.println("Erreur capteur !");
    while (1);
  }

  myImager.setResolution(64);          // 8x8
  myImager.setRangingFrequency(15);    // 15 Hz

  if (!myImager.startRanging()) {
    Serial.println("Erreur démarrage !");
    while (1);
  }

  // Connexion WiFi
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(300);
    Serial.print(".");
  }
  Serial.println("\nWiFi connecté !");
}

void loop() {
  if (myImager.isDataReady()) {
    myImager.getRangingData(&measurementData);

    // --- Affichage lisible matrice 8x8 ---
    Serial.println("Matrice 8x8 (distance en mm) :");
    for (int row = 0; row < 8; row++) {
      for (int col = 0; col < 8; col++) {
        int index = row * 8 + col;
        Serial.print(measurementData.distance_mm[index]);
        Serial.print("\t");  // tabulation pour aligner
      }
      Serial.println();
    }
    Serial.println("--------------------------");

    // --- Création JSON pour serveur ---
    String json = "{\"matrix\":[";
    for (int row = 0; row < 8; row++) {
      json += "[";
      for (int col = 0; col < 8; col++) {
        int index = row * 8 + col;
        float angle_deg = col * 5.625 + angle_offset;

        json += "{";
        json += "\"distance_mm\":" + String(measurementData.distance_mm[index]);
        json += ",\"angle_deg\":" + String(angle_deg);
        json += ",\"height_m\":" + String(height_m);
        json += "}";

        if (col < 7) json += ",";
      }
      json += "]";
      if (row < 7) json += ",";
    }
    json += "],\"timestamp\":\"" + String(millis()) + "\"}";

    Serial.println("JSON envoyé :");
    Serial.println(json);

    // --- Envoi HTTP ---
    HTTPClient http;
    http.begin(serverUrl);
    http.addHeader("Content-Type", "application/json");
    int httpCode = http.POST(json);
    Serial.println("Réponse serveur : " + String(httpCode));
    http.end();
  }

  delay(10);
}
