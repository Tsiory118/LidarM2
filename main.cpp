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

// --- Paramètres capteur ---
const float height_m = 4.0;      // Hauteur fixe
const float angle_offset = 60.0; // Angle de référence

void setup() {
  Serial.begin(115200);
  delay(500);

  // --- Initialisation I2C ---
  Wire.begin(21, 22);
  Wire.setClock(400000);

  Serial.println("Initialisation VL53L5CX...");
  if (!myImager.begin()) {
    Serial.println("❌ Capteur VL53L5CX non détecté !");
    while (1);
  }
  Serial.println("✔️ Capteur détecté !");

  myImager.setResolution(64);   // 8x8 zones
  myImager.setRangingFrequency(15); // 15 Hz

  if (!myImager.startRanging()) {
    Serial.println("❌ Impossible de démarrer le ranging !");
    while (1);
  }

  // --- Connexion WiFi ---
  Serial.println("Connexion WiFi...");
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(300);
    Serial.print(".");
  }
  Serial.println("\n✔️ WiFi connecté !");
  Serial.println("IP locale : " + WiFi.localIP().toString());
}

void loop() {
  // Vérifie si de nouvelles données sont prêtes
  if (myImager.isDataReady()) {
    myImager.getRangingData(&measurementData);

    // --- Création JSON matriciel 8x8 ---
    String json = "{\"matrix\":[";

    for (int row = 0; row < 8; row++) {
      json += "[";
      for (int col = 0; col < 8; col++) {
        int index = row * 8 + col;

        // Calcul des angles horizontaux (par cellule) + décalage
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

    // Ajout du timestamp
    json += "],\"timestamp\":\"" + String(millis()) + "\"}";

    Serial.println("JSON généré :");
    Serial.println(json);

    // --- Envoi HTTP POST ---
    if (WiFi.status() == WL_CONNECTED) {
      HTTPClient http;
      http.begin(serverUrl);
      http.addHeader("Content-Type", "application/json");

      int httpCode = http.POST(json);
      Serial.print("Réponse serveur : ");
      Serial.println(httpCode);

      http.end();
    } else {
      Serial.println("⚠️ WiFi déconnecté !");
    }
  }

  delay(50); // Ajuste la fréquence selon le ranging
}
