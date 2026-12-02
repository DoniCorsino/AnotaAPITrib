"""Rota GET /saude. Responde {"status": "ok"} para o Docker saber que a API está de pé."""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/saude")
async def saude():
    return {"status": "ok"}
