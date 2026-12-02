# Compila o simulador C++ com g++ e gera um binário estático pequeno.
FROM alpine:3.20 AS build
RUN apk add --no-cache g++
WORKDIR /src
COPY mqtt_min.hpp main.cpp ./
RUN g++ -std=c++17 -O2 -Wall -Wextra -static -o radar-sim main.cpp

FROM alpine:3.20
COPY --from=build /src/radar-sim /usr/local/bin/radar-sim
ENTRYPOINT ["radar-sim"]
CMD ["--host", "mqtt", "--intervalo", "10", "--dispositivos", "4"]
