#pragma once
// Configuração do dispositivo. Segredos reais vão em secrets.h (no .gitignore).
// Copie secrets.example.h para secrets.h e preencha.

#if __has_include("secrets.h")
#include "secrets.h"
#else
// Padrão: simulador Wokwi + Mosquitto local via gateway do Wokwi (VS Code)
#define WIFI_SSID   "Wokwi-GUEST"
#define WIFI_PASS   ""
#define MQTT_HOST   "host.wokwi.internal"
#define MQTT_PORT   1883
#define MQTT_TLS    0
#define MQTT_USER   ""
#define MQTT_PASS   ""
#endif

#define DEVICE_ID          "esp32-sala"
#define DEVICE_LAT         -23.5587
#define DEVICE_LON         -46.5997
#define INTERVALO_MS       60000UL     // 1 leitura por minuto

// Pinos (iguais ao diagram.json do Wokwi)
#define PINO_DHT           15
#define PINO_PM_SIMULADO   34          // potenciômetro simula o sensor de partículas
