// Radar do Ar — simulador nativo do ESP32 em C++17.
//
// Faz o mesmo que o firmware (device/src/main.cpp): lê PM2.5, temperatura e umidade e publica
// JSON em radar/{device_id}/leituras. Roda no PC ou no Docker, sem placa e sem Wokwi, simulando
// vários dispositivos espalhados pela cidade.
//
// Uso:  radar-sim [--host mqtt] [--porta 1883] [--intervalo 10] [--dispositivos 4] [--vezes 0]
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <csignal>
#include <cstdlib>
#include <cstdio>
#include <ctime>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#include "mqtt_min.hpp"

namespace {

constexpr double PI = 3.14159265358979323846;
std::atomic<bool> rodando{true};
void parar(int) { rodando = false; }

struct Dispositivo {
  std::string id;
  std::string bairro;
  double lat, lon;
  double base_pm25;   // poluição de fundo do local
  double frente = 0;  // estado do "clima" (autocorrelação entre leituras)
};

// Modelo de leitura: ciclo diário (picos 8h e 20h), massa de ar que muda devagar, ruído.
struct Leitura {
  double pm25, temperatura, umidade;
};

Leitura ler_sensor(Dispositivo& d, std::mt19937& rng) {
  std::normal_distribution<double> ruido(0.0, 1.0);
  const std::time_t agora = std::time(nullptr);
  std::tm utc{};
#ifdef _WIN32
  gmtime_s(&utc, &agora);
#else
  gmtime_r(&agora, &utc);
#endif
  const double hora = std::fmod(utc.tm_hour + utc.tm_min / 60.0 - 3.0 + 24.0, 24.0);  // hora de Brasília
  const double pico = 6.0 * std::exp(-std::pow(hora - 20.0, 2) / 8.0) + 3.0 * std::exp(-std::pow(hora - 8.0, 2) / 4.0);
  d.frente = 0.92 * d.frente + 0.8 * ruido(rng);

  Leitura l{};
  l.pm25 = std::max(1.0, d.base_pm25 + pico + 3.0 * d.frente + 1.2 * ruido(rng));
  l.temperatura = 21.0 + 5.0 * std::sin(2 * PI * (hora - 9.0) / 24.0) + 0.5 * ruido(rng);
  l.umidade = std::clamp(72.0 - 1.8 * (l.temperatura - 21.0) + 2.0 * ruido(rng), 20.0, 100.0);
  return l;
}

std::string arred(double v) {
  char buf[32];
  std::snprintf(buf, sizeof buf, "%.1f", v);
  return buf;
}

// Mesmo JSON do firmware (ArduinoJson) + bairro, para o mapa e o ranking.
std::string json(const Dispositivo& d, const Leitura& l) {
  std::ostringstream o;
  o << "{\"device_id\":\"" << d.id << "\",\"pm25\":" << arred(l.pm25)
    << ",\"temperatura\":" << arred(l.temperatura) << ",\"umidade\":" << arred(l.umidade)
    << ",\"lat\":" << d.lat << ",\"lon\":" << d.lon << ",\"bairro\":\"" << d.bairro << "\"}";
  return o.str();
}

std::string arg(int argc, char** argv, const std::string& nome, const std::string& padrao) {
  for (int i = 1; i + 1 < argc; ++i)
    if (argv[i] == nome) return argv[i + 1];
  return padrao;
}

}  // namespace

int main(int argc, char** argv) {
  std::signal(SIGINT, parar);
  std::signal(SIGTERM, parar);

  const std::string host = arg(argc, argv, "--host", std::getenv("MQTT_HOST") ? std::getenv("MQTT_HOST") : "localhost");
  const int porta = std::stoi(arg(argc, argv, "--porta", "1883"));
  const int intervalo = std::stoi(arg(argc, argv, "--intervalo", "10"));
  const int quantos = std::stoi(arg(argc, argv, "--dispositivos", "4"));
  const long vezes = std::stol(arg(argc, argv, "--vezes", "0"));  // 0 = para sempre

  std::vector<Dispositivo> frota = {
      {"esp32-sala-mooca", "Mooca", -23.5560, -46.5960, 18},
      {"esp32-varanda-pinheiros", "Pinheiros", -23.5650, -46.6880, 14},
      {"esp32-escola-santana", "Santana", -23.5000, -46.6240, 11},
      {"esp32-parque-butanta", "Butantã", -23.5720, -46.7100, 9},
      {"esp32-loja-bras", "Brás", -23.5420, -46.6160, 17},
      {"esp32-oficina-ipiranga", "Ipiranga", -23.5890, -46.6070, 16},
  };
  frota.resize(std::clamp<size_t>(quantos, 1, frota.size()));

  std::mt19937 rng(std::random_device{}());
  mqtt::Cliente cliente(host, porta, "radar-sim-" + std::to_string(rng() % 100000));
  std::cout << "Radar do Ar · simulador ESP32 (C++17) · " << frota.size() << " dispositivos → "
            << host << ":" << porta << " a cada " << intervalo << " s" << std::endl;

  long rodada = 0;
  while (rodando && (vezes == 0 || rodada < vezes)) {
    try {
      if (!cliente.conectado()) {
        cliente.conectar();
        std::cout << "MQTT conectado" << std::endl;
      }
      for (auto& d : frota) {
        const auto l = ler_sensor(d, rng);
        const auto payload = json(d, l);
        cliente.publicar("radar/" + d.id + "/leituras", payload);
        std::cout << "publicado " << payload << std::endl;
      }
      ++rodada;
    } catch (const std::exception& e) {
      std::cerr << "erro: " << e.what() << " — nova tentativa em 5 s" << std::endl;
      std::this_thread::sleep_for(std::chrono::seconds(5));
      continue;
    }
    for (int s = 0; s < intervalo && rodando; ++s) {
      std::this_thread::sleep_for(std::chrono::seconds(1));
      if (s % 30 == 29) cliente.ping();  // mantém a sessão viva em intervalos longos
    }
  }
  cliente.desconectar();
  std::cout << "encerrado após " << rodada << " rodadas" << std::endl;
  return 0;
}
