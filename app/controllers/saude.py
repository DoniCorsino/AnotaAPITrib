"""Rota GET /saude. Responde {"status": "ok"} para o Docker saber que a API está de pé."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/saude")
async def saude():
    return {"status": "ok"}
