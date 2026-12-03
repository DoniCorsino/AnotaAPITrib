"""Servidor: monta o app, registra as rotas de api/ e abre o pool HTTP. POST /v1/calcular é a rota principal."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from app.acesso.dependencia import exigir_chave
from app.acesso.registro import registrar_chamada
from app.api import auditoria, calculo, cbenef, danfse, erros, interno, saude
from app.comum import http as clientes


@asynccontextmanager
async def ciclo_de_vida(_):
    clientes.abrir()
    yield
    await clientes.fechar()


app = FastAPI(title="service", version="0.4.0", lifespan=ciclo_de_vida)
erros.registrar(app)
app.middleware("http")(registrar_chamada)
app.include_router(saude.router)
app.include_router(interno.router)
for modulo in (calculo, auditoria, cbenef, danfse):
    app.include_router(modulo.router, dependencies=[Depends(exigir_chave)])
