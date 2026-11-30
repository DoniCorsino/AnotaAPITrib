# Contexto de build: a raiz do repositório, para o pacote se chamar "service" dentro da imagem.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app

COPY service/requirements.txt service/requirements.txt
RUN pip install --no-cache-dir -r service/requirements.txt

COPY service service

RUN useradd --system --uid 10001 app
USER app

ENV WORKERS=4
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/saude', timeout=2)"
CMD ["sh", "-c", "exec uvicorn service.main:app --host 0.0.0.0 --port 8000 --workers ${WORKERS}"]
