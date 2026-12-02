"""Endereços e limites, todos por variável de ambiente (valores padrão: rede do docker compose).

Camada: Config. Responde: onde ficam endereços, tempos e limites (variáveis de ambiente).
"""

from __future__ import annotations

import os

REGIME_REGULAR_URL = os.getenv("REGIME_REGULAR_URL", "http://regime-regular:8080/api")
SIMPLES_NACIONAL_URL = os.getenv(
    "SIMPLES_NACIONAL_URL", "http://simples-nacional:8082/api"
)
GERADOR_DANFSE_URL = os.getenv("GERADOR_DANFSE_URL", "http://gerador-danfse:8080")

# uma calculadora lenta não pode segurar o serviço inteiro
TIMEOUT_SEGUNDOS = float(os.getenv("TIMEOUT_SEGUNDOS", "5"))
MAX_CONEXOES = int(os.getenv("MAX_CONEXOES", "100"))
# XML de NF-e enviado para auditoria
MAX_XML_BYTES = int(os.getenv("MAX_XML_BYTES", str(5 * 1024 * 1024)))

# chaves de API: armazenamento SQLite, obrigatoriedade e limite de falhas por IP
CHAVES_DB_PATH = os.getenv("CHAVES_DB_PATH", "chaves.db")
AUTENTICACAO_OBRIGATORIA = os.getenv("AUTENTICACAO_OBRIGATORIA", "false").lower() == "true"
LIMITE_FALHAS_POR_IP = int(os.getenv("LIMITE_FALHAS_POR_IP", "20"))
JANELA_SEGUNDOS = int(os.getenv("JANELA_SEGUNDOS", "60"))
# origens (IPs do nginx) cujo X-Forwarded-For o uvicorn aceita; usado em --forwarded-allow-ips
IPS_PROXY_CONFIAVEIS = os.getenv("IPS_PROXY_CONFIAVEIS", "127.0.0.1")
