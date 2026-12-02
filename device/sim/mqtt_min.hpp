// mqtt_min.hpp — cliente MQTT 3.1.1 mínimo (CONNECT, PUBLISH QoS 0, PINGREQ, DISCONNECT).
// Sem dependências: só sockets TCP (POSIX ou Winsock). Suficiente para um sensor que só publica.
#pragma once

#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>

#ifdef _WIN32
  #include <winsock2.h>
  #include <ws2tcpip.h>
  #pragma comment(lib, "ws2_32.lib")
  using socket_t = SOCKET;
  inline void fechar_socket(socket_t s) { closesocket(s); }
  constexpr socket_t SOCKET_INVALIDO = INVALID_SOCKET;
#else
  #include <netdb.h>
  #include <sys/socket.h>
  #include <unistd.h>
  using socket_t = int;
  inline void fechar_socket(socket_t s) { close(s); }
  constexpr socket_t SOCKET_INVALIDO = -1;
#endif

namespace mqtt {

class Cliente {
 public:
  Cliente(std::string host, int porta, std::string client_id, uint16_t keepalive_s = 60)
      : host_(std::move(host)), porta_(porta), id_(std::move(client_id)), keepalive_(keepalive_s) {
#ifdef _WIN32
    WSADATA w;
    WSAStartup(MAKEWORD(2, 2), &w);
#endif
  }
  ~Cliente() { desconectar(); }

  bool conectado() const { return sock_ != SOCKET_INVALIDO; }

  // Abre o TCP e envia CONNECT; espera CONNACK com código 0.
  void conectar() {
    desconectar();
    addrinfo dicas{}, *res = nullptr;
    dicas.ai_family = AF_UNSPEC;
    dicas.ai_socktype = SOCK_STREAM;
    if (getaddrinfo(host_.c_str(), std::to_string(porta_).c_str(), &dicas, &res) != 0)
      throw std::runtime_error("DNS falhou para " + host_);
    for (auto* p = res; p; p = p->ai_next) {
      socket_t s = socket(p->ai_family, p->ai_socktype, p->ai_protocol);
      if (s == SOCKET_INVALIDO) continue;
      if (::connect(s, p->ai_addr, static_cast<int>(p->ai_addrlen)) == 0) { sock_ = s; break; }
      fechar_socket(s);
    }
    freeaddrinfo(res);
    if (!conectado()) throw std::runtime_error("TCP recusado em " + host_ + ":" + std::to_string(porta_));

    std::vector<uint8_t> corpo;
    escrever_string(corpo, "MQTT");          // nome do protocolo
    corpo.push_back(4);                      // nível 4 = MQTT 3.1.1
    corpo.push_back(0x02);                   // flags: clean session
    corpo.push_back(keepalive_ >> 8);
    corpo.push_back(keepalive_ & 0xFF);
    escrever_string(corpo, id_);             // payload: client id
    enviar_pacote(0x10, corpo);              // CONNECT

    uint8_t connack[4];
    if (!receber(connack, 4) || connack[0] != 0x20 || connack[3] != 0) {
      desconectar();
      throw std::runtime_error("CONNACK recusado pelo broker");
    }
  }

  // PUBLISH com QoS 0 (fire-and-forget, como o PubSubClient no ESP32).
  void publicar(const std::string& topico, const std::string& payload) {
    std::vector<uint8_t> corpo;
    escrever_string(corpo, topico);
    corpo.insert(corpo.end(), payload.begin(), payload.end());
    enviar_pacote(0x30, corpo);
  }

  void ping() { enviar_pacote(0xC0, {}); }

  void desconectar() {
    if (!conectado()) return;
    try { enviar_pacote(0xE0, {}); } catch (...) {}
    fechar_socket(sock_);
    sock_ = SOCKET_INVALIDO;
  }

 private:
  static void escrever_string(std::vector<uint8_t>& b, const std::string& s) {
    b.push_back(static_cast<uint8_t>(s.size() >> 8));
    b.push_back(static_cast<uint8_t>(s.size() & 0xFF));
    b.insert(b.end(), s.begin(), s.end());
  }

  // Cabeçalho fixo + "remaining length" em codificação variável (até 4 bytes).
  void enviar_pacote(uint8_t tipo, const std::vector<uint8_t>& corpo) {
    std::vector<uint8_t> pacote{tipo};
    size_t restante = corpo.size();
    do {
      uint8_t byte = restante % 128;
      restante /= 128;
      if (restante > 0) byte |= 0x80;
      pacote.push_back(byte);
    } while (restante > 0);
    pacote.insert(pacote.end(), corpo.begin(), corpo.end());
    size_t enviado = 0;
    while (enviado < pacote.size()) {
      int n = send(sock_, reinterpret_cast<const char*>(pacote.data() + enviado),
                   static_cast<int>(pacote.size() - enviado), 0);
      if (n <= 0) { fechar_socket(sock_); sock_ = SOCKET_INVALIDO; throw std::runtime_error("conexão caiu"); }
      enviado += static_cast<size_t>(n);
    }
  }

  bool receber(uint8_t* buf, int n) {
    int lido = 0;
    while (lido < n) {
      int r = recv(sock_, reinterpret_cast<char*>(buf + lido), n - lido, 0);
      if (r <= 0) return false;
      lido += r;
    }
    return true;
  }

  std::string host_;
  int porta_;
  std::string id_;
  uint16_t keepalive_;
  socket_t sock_ = SOCKET_INVALIDO;
};

}  // namespace mqtt
