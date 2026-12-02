# Contexto de build: a raiz do repositório. Uma imagem só: controllers, services e models em app/.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app

COPY requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY app app

RUN useradd --system --uid 10001 app && mkdir -p /dados && chown app /dados
USER app

ENV WORKERS=4
# IP do nginx na rede do compose (172.28.0.10): só ele pode definir X-Forwarded-For
ENV IPS_PROXY_CONFIAVEIS=172.28.0.10
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/saude', timeout=2)"
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${WORKERS} --proxy-headers --forwarded-allow-ips ${IPS_PROXY_CONFIAVEIS}"]
