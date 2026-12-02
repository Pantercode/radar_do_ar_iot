FROM python:3.12-slim

WORKDIR /app
COPY . .
RUN pip install --no-cache-dir ".[relatorio,alertas]"

ENV PYTHONUNBUFFERED=1 PORT=8000
EXPOSE 8000
# Imagem para rodar local (docker compose); em produção a API roda como função na Vercel.
# O worker sobrescreve o comando (python -m ingestion.scheduler)
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT}"]
