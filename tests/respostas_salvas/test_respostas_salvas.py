"""Rede de segurança do refactor: a resposta completa de POST /v1/calcular não pode mudar.

Cada caso de `casos.py` roda pelo endpoint, com a Receita simulada, e a resposta mais os JSONs enviados à Receita
são comparados com `golden/<caso>.json`. Só usa o que é público (o app, o httpx e o JSON), então sobrevive a
mover arquivos de lugar. Para regravar de propósito: `REGRAVAR=1 python -m pytest tests/respostas_salvas`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app

from tests.respostas_salvas.casos import CASOS

GOLDEN = Path(__file__).parent / "golden"


def _sem_id(valor):
    # o payload do Simples leva um uuid novo a cada chamada
    if isinstance(valor, dict):
        return {k: ("<id>" if k == "id" else _sem_id(v)) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_sem_id(v) for v in valor]
    return valor


def _tributos_receita(url: str, corpo: dict) -> dict:
    itens = corpo.get("itens", [])
    if "simples-nacional" in url:
        objeto = {
            "estadoItem": "CALCULADO",
            "erros": [],
            "tribCalc": {
                "vBC": "100.00",
                "pCBSSN": "0.90",
                "vCBSSN": "0.90",
                "pIBSSN": "0.10",
                "vIBSSN": "0.10",
                "vCBSPendSusp": "0.00",
                "vIBSPendSusp": "0.00",
            },
        }
    else:
        objeto = {
            "estadoItem": "CALCULADO",
            "erros": [],
            "tribCalc": {
                "IBSCBS": {
                    "CST": "000",
                    "cClassTrib": "000001",
                    "gIBSCBS": {
                        "vBC": "100.00",
                        "gIBSUF": {"pIBSUF": "0.1000", "vIBSUF": "0.10"},
                        "gIBSMun": {"pIBSMun": "0.0000", "vIBSMun": "0.00"},
                        "vIBS": "0.10",
                        "gCBS": {"pCBS": "0.9000", "vCBS": "0.90"},
                    },
                }
            },
        }
    return {"objetos": [objeto for _ in itens]}


@pytest.fixture
def receita(monkeypatch):
    estado = {"modo": "ok", "chamadas": []}

    async def post(self, url, **kw):
        corpo = json.loads(kw["content"])
        estado["chamadas"].append({"url": url, "corpo": _sem_id(corpo)})
        modo = estado["modo"]
        if modo == "fora_do_ar":
            raise httpx.ConnectError("sem rede")
        if modo == "erro_500":
            return httpx.Response(500, json={"erro": "falha"})
        if modo == "recusa_400":
            return httpx.Response(400, json={"errors": [{"code": "REG-037", "detail": "recusado"}]})
        resposta = _tributos_receita(url, corpo)
        if modo == "item_com_erro":
            resposta["objetos"][-1] = {
                "estadoItem": "INCONSISTENCIA_ENTRADA",
                "erros": [{"code": "REG-037", "detail": "item recusado"}],
                "tribCalc": None,
            }
        return httpx.Response(200, json=resposta)

    async def get(self, url, params=None, **kw):
        ncm = (params or {}).get("ncm", "")
        return httpx.Response(
            200,
            json={
                "capitulo": ncm[:2],
                "posicao": ncm[:4],
                "tributadoPeloImpostoSeletivo": ncm.startswith("2402"),
                "temAliquotaAdValorem": ncm.startswith("2402"),
                "temAliquotaAdRem": False,
                "unidade": "UN",
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    return estado


@pytest.mark.parametrize("caso", sorted(CASOS))
def test_resposta_igual_a_salva(caso, receita):
    nota, modo = CASOS[caso]
    receita["modo"] = modo
    with TestClient(app) as cliente:
        resposta = cliente.post("/v1/calcular", json=nota)
    atual = {
        "status": resposta.status_code,
        "chamadas_receita": receita["chamadas"],
        "resposta": resposta.json(),
    }
    arquivo = GOLDEN / f"{caso}.json"
    if os.environ.get("REGRAVAR"):
        arquivo.write_text(json.dumps(atual, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    assert arquivo.exists(), f"sem resposta salva para {caso}: rode com REGRAVAR=1"
    assert atual == json.loads(arquivo.read_text(encoding="utf-8"))


def test_todo_arquivo_salvo_tem_caso():
    assert {p.stem for p in GOLDEN.glob("*.json")} == set(CASOS)
