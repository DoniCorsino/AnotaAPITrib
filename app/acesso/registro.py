"""Registro de cada chamada: rota, status, duração, IP e nome da chave (nunca o valor).

Camada: Acesso. Responde: o que fica no log de cada chamada à API.
"""

from __future__ import annotations

import logging
import time

from fastapi import Request

log = logging.getLogger("app.acesso")
if not log.handlers:
    _saida = logging.StreamHandler()
    _saida.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    log.addHandler(_saida)
    log.setLevel(logging.INFO)


async def registrar_chamada(request: Request, call_next):
    inicio = time.perf_counter()
    resposta = await call_next(request)
    ms = (time.perf_counter() - inicio) * 1000
    ip = request.client.host if request.client else "desconhecido"
    nome = getattr(request.state, "chave_nome", None) or "-"
    log.info("chamada rota=%s status=%s ms=%.1f ip=%s chave=%s", request.url.path, resposta.status_code, ms, ip, nome)
    return resposta
