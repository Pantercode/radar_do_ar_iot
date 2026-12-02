#pragma once
// Copie para secrets.h (ignorado pelo Git) e preencha.
#define WIFI_SSID   "minha-rede"
#define WIFI_PASS   "minha-senha"

// Produção (a Vercel não expõe TCP): broker gerenciado gratuito com TLS, ex. HiveMQ Cloud.
// Alternativa sem broker: POST https://radar-do-ar.vercel.app/api/dispositivos/leituras
// com o cabeçalho X-Device-Token.
#define MQTT_HOST   "xxxxxxxx.s1.eu.hivemq.cloud"
#define MQTT_PORT   8883
#define MQTT_TLS    1
#define MQTT_USER   "radar-esp32"
#define MQTT_PASS   "senha-do-broker"
