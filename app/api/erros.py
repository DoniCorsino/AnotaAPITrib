"""Transforma os erros do sistema em resposta HTTP: 422 para entrada inválida, ou o status que o cálculo devolveu."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.acesso.erros import ChaveInvalida, LimiteExcedido
from app.comum.erros import CalculoLocalRecusou, EntradaInvalida


def registrar(app: FastAPI) -> None:
    @app.exception_handler(EntradaInvalida)
    async def entrada_invalida_com_codigo(_, erro: EntradaInvalida):
        return JSONResponse(
            {"erro": str(erro), "code": erro.codigo, "pointer": erro.pointer},
            status_code=422,
        )

    @app.exception_handler(ValueError)
    async def entrada_invalida(_, erro: Exception):
        return JSONResponse({"erro": str(erro)}, status_code=422)

    @app.exception_handler(CalculoLocalRecusou)
    async def calculo_local_recusou(_, erro: CalculoLocalRecusou):
        return JSONResponse(erro.corpo, status_code=erro.status)

    @app.exception_handler(ChaveInvalida)
    async def chave_invalida(_, __: ChaveInvalida):
        return JSONResponse(
            {"erro": "chave_ausente_ou_invalida", "mensagem": "Chave de API ausente ou inválida."},
            status_code=401,
        )

    @app.exception_handler(LimiteExcedido)
    async def limite_excedido(_, erro: LimiteExcedido):
        return JSONResponse(
            {"erro": "limite_excedido", "mensagem": "Muitas falhas de autenticação deste IP. Tente de novo depois."},
            status_code=429,
            headers={"Retry-After": str(erro.retry_after)},
        )
