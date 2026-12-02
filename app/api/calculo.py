"""Rota POST /v1/calcular. Recebe a nota e devolve os tributos (ICMS, IPI, PIS/COFINS e IBS/CBS) num JSON só.

Camada: API. Responde: qual é a rota principal de cálculo.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body

from app.api.exemplos import EXEMPLOS
from app.calculo import calculo

router = APIRouter()


@router.post("/v1/calcular")
async def calcular(
    nota: Annotated[dict, Body(openapi_examples=EXEMPLOS)],
):
    return await calculo.calcular(nota)
