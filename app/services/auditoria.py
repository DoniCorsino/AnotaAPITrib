"""Auditoria de NF-e. Aceita só o modelo 55 e chama a auditoria de tributos/auditoria.py."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from fastapi.concurrency import run_in_threadpool

from app.comum.erros import EntradaInvalida, LegadoRecusou
from app.services.tributos.auditoria import auditar as auditar_xml

_MODELO = re.compile(rb"<(?:\w+:)?mod>\s*(\d+)\s*</")


def conferir_modelo(xml: bytes) -> None:
    modelo = _MODELO.search(xml)
    if modelo and modelo.group(1) != b"55":
        raise EntradaInvalida(
            f"a auditoria cobre só NF-e (mod 55); o XML é do modelo {modelo.group(1).decode()}",
            "SVC-114",
            "#/ide/mod",
        )


async def auditar(xml: bytes, regime: str | None) -> dict:
    conferir_modelo(xml)
    try:
        relatorio = await run_in_threadpool(auditar_xml, xml, regime=regime)
    except (LookupError, TypeError, ValueError, ET.ParseError) as erro:
        raise LegadoRecusou(422, {"erro": str(erro)}) from erro
    return relatorio.como_dict()
