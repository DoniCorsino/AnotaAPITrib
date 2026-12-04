"""IBS/CBS: monta o payload, chama a calculadora da Receita e traduz a resposta (ou o erro) de cada item.

Camada: Tributo IBS/CBS. Responde: como a requisição à Receita é feita e seus erros tratados.
"""

from __future__ import annotations

from datetime import date

import httpx

from app.comum import http as clientes
from app.comum.erros import EntradaInvalida
from app.tributos.ibs_cbs.roteamento import Rota


def falha(n: int, estado: str, codigo: str, detalhe) -> list[dict]:
    return [
        {"estado": estado, "erros": [{"code": codigo, "detail": detalhe}]}
        for _ in range(n)
    ]


async def calcular_ibs_cbs(nota: dict, locais: dict, rota: Rota) -> list[dict]:
    """Nunca levanta: se o IBS/CBS falhar, os tributos locais já calculados continuam valendo."""
    n = len(nota["itens"])
    if date.fromisoformat(nota["data"]).year < rota.ano_inicio:
        return [
            {
                "estado": "NAO_APLICAVEL",
                "erros": [],
                "motivo": rota.motivo_antes_do_ano,
            }
            for _ in range(n)
        ]
    try:
        payload = rota.montar(nota, locais)
    except EntradaInvalida as erro:
        return [
            {
                "estado": "INCONSISTENCIA_ENTRADA",
                "erros": [
                    {"code": erro.codigo, "detail": str(erro), "pointer": erro.pointer}
                ],
            }
            for _ in range(n)
        ]
    try:
        resposta = await clientes.post(rota.url, payload)
    except httpx.HTTPError as erro:
        return falha(
            n,
            "FALHA_TECNICA",
            "SVC-002",
            f"{rota.nome} indisponível: {type(erro).__name__}",
        )
    if resposta.status_code >= 500:
        return falha(
            n,
            "FALHA_TECNICA",
            "SVC-003",
            f"{rota.nome} respondeu {resposta.status_code}",
        )
    corpo = resposta.json()
    if resposta.status_code != 200:  # operação inteira recusada pela Receita
        return [
            {
                "estado": "INCONSISTENCIA_ENTRADA",
                "erros": corpo.get("errors") or [corpo],
            }
            for _ in range(n)
        ]
    itens = rota.ler(corpo)
    if payload.get("data", nota["data"]) != nota["data"]:  # data enviada ajustada (Simples antes de 2027): fica à vista
        for item in itens:
            item["data_calculo"] = payload["data"]
    return itens
