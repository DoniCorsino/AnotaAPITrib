"""Transforma os erros do sistema em resposta HTTP: 422 para entrada inválida, ou o status que o cálculo devolveu."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.comum.erros import EntradaInvalida, LegadoRecusou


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

    @app.exception_handler(LegadoRecusou)
    async def legado_recusou(_, erro: LegadoRecusou):
        return JSONResponse(erro.corpo, status_code=erro.status)
