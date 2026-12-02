"""Rota POST /v1/calcular. Recebe a nota e devolve os tributos (ICMS, IPI, PIS/COFINS e IBS/CBS) num JSON só."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body

from app.models.exemplos import EXEMPLOS
from app.services import calculo

router = APIRouter()


@router.post("/v1/calcular")
async def calcular(
    nota: Annotated[dict, Body(openapi_examples=EXEMPLOS)],
):
    return await calculo.calcular(nota)
