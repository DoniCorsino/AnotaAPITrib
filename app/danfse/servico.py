"""DANFSe: manda o XML da NFS-e para o gerador da Receita e devolve a resposta."""

from __future__ import annotations

import httpx

from app import config
from app.comum import http as clientes


async def gerar(xml: bytes, stc: str | None, canhoto: str | None) -> httpx.Response:
    params = {k: v for k, v in (("stc", stc), ("canhoto", canhoto)) if v is not None}
    return await clientes.post_xml(
        f"{config.GERADOR_DANFSE_URL}/api/danfse", xml, params or None
    )
