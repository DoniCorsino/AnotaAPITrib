"""Valida o cabeçalho X-API-Key e aplica o limite de falhas por IP. Usado pelas rotas de negócio e pela rota interna do nginx.

Camada: Acesso. Responde: quem pode chamar a API, e quando um IP é bloqueado por falhar demais.
"""

from __future__ import annotations

import logging
import time

from fastapi import Request

from app import config
from app.acesso import armazenamento, chaves
from app.acesso.erros import ChaveInvalida, LimiteExcedido

log = logging.getLogger("app.acesso")


def verificar_chave(request: Request) -> None:
    if not config.AUTENTICACAO_OBRIGATORIA:
        return
    ip = request.client.host if request.client else "desconhecido"
    agora = time.time()
    espera = armazenamento.segundos_de_bloqueio(ip, agora)
    if espera is not None:
        log.warning("ip bloqueado por falhas ip=%s rota=%s", ip, request.url.path)
        raise LimiteExcedido(espera)
    valor = request.headers.get("x-api-key")
    nome = armazenamento.chave_ativa(chaves.hash_de(valor)) if valor else None
    if nome is None:
        armazenamento.registrar_falha(ip, agora)
        log.info("chave recusada ip=%s rota=%s", ip, request.url.path)
        raise ChaveInvalida()
    request.state.chave_nome = nome


def exigir_chave(request: Request) -> None:
    """Dependência FastAPI. Síncrona, para rodar fora do loop de eventos."""
    verificar_chave(request)
