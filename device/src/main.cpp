// Radar do Ar — firmware do ESP32
// Lê PM2.5 (simulado por potenciômetro ou PMS5003/SDS011 real), temperatura e umidade (DHT22)
// e publica JSON em radar/{DEVICE_ID}/leituras a cada 60 s. Reconecta Wi-Fi e MQTT sozinho.
#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <DHT.h>
#include "config.h"

#if MQTT_TLS
WiFiClientSecure net;
#else
WiFiClient net;
#endif
PubSubClient mqtt(net);
DHT dht(PINO_DHT, DHT22);

unsigned long ultimaLeitura = 0;
const String topico = String("radar/") + DEVICE_ID + "/leituras";

float lerPM25() {
  // 0..4095 do ADC → 0..150 µg/m³. Troque por leitura do PMS5003 no hardware real.
  return analogRead(PINO_PM_SIMULADO) * 150.0f / 4095.0f;
}

void conectarWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  Serial.printf("Wi-Fi: conectando em %s", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.printf("\nWi-Fi ok: %s\n", WiFi.localIP().toString().c_str());
}

void conectarMQTT() {
  while (!mqtt.connected()) {
    Serial.printf("MQTT: conectando em %s:%d... ", MQTT_HOST, MQTT_PORT);
    bool ok = strlen(MQTT_USER) ? mqtt.connect(DEVICE_ID, MQTT_USER, MQTT_PASS)
                                : mqtt.connect(DEVICE_ID);
    if (ok) {
      Serial.println("ok");
    } else {
      Serial.printf("falhou (rc=%d), nova tentativa em 5 s\n", mqtt.state());
      delay(5000);
    }
  }
}

void publicarLeitura(float pm25, float temp, float umid) {
  JsonDocument doc;
  doc["device_id"] = DEVICE_ID;
  doc["pm25"] = roundf(pm25 * 10) / 10;
  if (!isnan(temp)) doc["temperatura"] = roundf(temp * 10) / 10;
  if (!isnan(umid)) doc["umidade"] = roundf(umid * 10) / 10;
  doc["lat"] = DEVICE_LAT;
  doc["lon"] = DEVICE_LON;

  char payload[256];
  size_t n = serializeJson(doc, payload);
  bool ok = mqtt.publish(topico.c_str(), (const uint8_t*)payload, n, false);
  Serial.printf("%s %s\n", ok ? "publicado" : "FALHA", payload);
}

void setup() {
  Serial.begin(115200);
  dht.begin();
  conectarWiFi();
#if MQTT_TLS
  net.setInsecure();  // simplificação de portfólio; em produção use setCACert()
#endif
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(512);
}

void loop() {
  conectarWiFi();
  conectarMQTT();
  mqtt.loop();

  if (millis() - ultimaLeitura >= INTERVALO_MS || ultimaLeitura == 0) {
    ultimaLeitura = millis();
    publicarLeitura(lerPM25(), dht.readTemperature(), dht.readHumidity());
  }
}
