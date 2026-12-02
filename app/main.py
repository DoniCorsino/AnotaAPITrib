"""Servidor: monta o app, registra os controllers e abre o pool HTTP. POST /v1/calcular é a rota principal."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.comum import http as clientes
from app.controllers import auditoria, calculo, danfse, erros, saude


@asynccontextmanager
async def ciclo_de_vida(_):
    clientes.abrir()
    yield
    await clientes.fechar()


app = FastAPI(title="service", version="0.4.0", lifespan=ciclo_de_vida)
erros.registrar(app)
for modulo in (saude, calculo, auditoria, danfse):
    app.include_router(modulo.router)
