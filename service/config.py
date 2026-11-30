"""Endereços e limites, todos por variável de ambiente (valores padrão: rede do docker compose)."""

from __future__ import annotations

import os
from datetime import date

TRIBUTOS_BR_URL = os.getenv("TRIBUTOS_BR_URL", "http://tributos-br:8000")
REGIME_REGULAR_URL = os.getenv("REGIME_REGULAR_URL", "http://regime-regular:8080/api")
SIMPLES_NACIONAL_URL = os.getenv(
    "SIMPLES_NACIONAL_URL", "http://simples-nacional:8082/api"
)
GERADOR_DANFSE_URL = os.getenv("GERADOR_DANFSE_URL", "http://gerador-danfse:8080")

# uma calculadora lenta não pode segurar o serviço inteiro
TIMEOUT_SEGUNDOS = float(os.getenv("TIMEOUT_SEGUNDOS", "5"))
MAX_CONEXOES = int(os.getenv("MAX_CONEXOES", "100"))
# data (YYYY-MM-DD) a partir da qual valor_nota e valor_total somam IBS, CBS e IS (NT 2025.002 v1.53, VB01-10 e W60-10)
INICIO_SOMA_IBS_CBS_NO_VALOR = date.fromisoformat(
    os.getenv("INICIO_SOMA_IBS_CBS_NO_VALOR", "2027-01-01")
)
# XML de NF-e enviado para auditoria
MAX_XML_BYTES = int(os.getenv("MAX_XML_BYTES", str(5 * 1024 * 1024)))
