"""Apoio das rotas que recebem XML: recusa corpo grande demais (413) e descreve o corpo no /docs."""

from __future__ import annotations

from fastapi.responses import JSONResponse

from app import config

CORPO_XML = {
    "requestBody": {
        "required": True,
        "content": {"application/xml": {"schema": {"type": "string"}}},
    }
}


def acima_do_limite(xml: bytes) -> JSONResponse | None:
    if len(xml) <= config.MAX_XML_BYTES:
        return None
    return JSONResponse(
        {
            "erro": f"XML maior que {config.MAX_XML_BYTES} bytes",
            "code": "SVC-115",
            "pointer": None,
        },
        status_code=413,
    )
