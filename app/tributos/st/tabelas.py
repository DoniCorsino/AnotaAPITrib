"""Tabelas da ST: acordos entre UFs (protocolos e convênios), MVA e CEST, por data de vigência.

Para atualizar: edite dados/st_acordos.csv e dados/mva.csv; `python scripts/atualizar_convenios.py` regrava dados/cest.csv.

Camada: Tributo ST. Responde: de onde vêm acordos, MVA e CEST.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache

from app.comum import leitor, prefixos_ncm
from app.comum.dominio import D


@dataclass(frozen=True)
class AcordoST:
    codigo: str
    ato: str
    base: str  # mva | preco (PMPF, preço sugerido)
    mva: Decimal | None  # a do próprio ato; None quando vale a legislação do destino
    fundamento: str


@lru_cache(maxsize=1)
def _cest() -> dict[str, tuple[str, ...]]:
    tabela: dict[str, list[str]] = {}
    for linha in leitor.ler("app.tributos.st", "cest.csv"):
        tabela.setdefault(linha["cest"], []).append(linha["ncm"])
    return {cest: tuple(ncms) for cest, ncms in tabela.items()}


def conferir_cest(cest: str, ncm: str) -> None:
    """Conv. 142/18, cl. 7ª."""
    ncms = _cest().get(cest)
    if ncms is None:
        raise ValueError(f"CEST {cest} não existe no Conv. ICMS 142/2018")
    if not prefixos_ncm.cobre(ncms, ncm):
        raise ValueError(f"NCM {ncm} não pertence ao CEST {cest}")


@lru_cache(maxsize=1)
def _mva() -> list[dict[str, str]]:
    return leitor.ler("app.tributos.st", "mva.csv")


def mva(uf_destino: str, ncm: str, cest: str | None, data: date) -> tuple[Decimal, str] | None:
    """MVA original por UF de destino e CEST."""
    candidatas = []
    for linha in _mva():
        if linha["uf"] != uf_destino or not leitor.vigente(linha, data):
            continue
        if linha["cest"] and linha["cest"] != (cest or ""):
            continue
        prefixo = next((p for p in linha["ncm"].split("|") if ncm.startswith(p)), None)
        if prefixo is not None:
            candidatas.append((bool(linha["cest"]), len(prefixo), linha))
    if not candidatas:
        return None
    linha = max(candidatas, key=lambda c: c[:2])[2]
    return D(linha["mva"]), linha["fundamento"]


@lru_cache(maxsize=1)
def _acordos() -> list[dict[str, str]]:
    return leitor.ler("app.tributos.st", "st_acordos.csv")


def _excluido(excecoes: str, cest: str, uf_origem: str, uf_destino: str) -> bool:
    """cest:p1,p2 (sempre) | uf:XX:p1,p2 (XX na origem ou no destino) | destino:XX:p1,p2. Sem prefixo, vale tudo."""
    for regra in filter(None, excecoes.split("|")):
        partes = regra.split(":")
        prefixos = [p for p in partes[-1].split(",") if p]
        if partes[0] == "uf" and partes[1] not in (uf_origem, uf_destino):
            continue
        if partes[0] == "destino" and partes[1] != uf_destino:
            continue
        if not prefixos or any(cest.startswith(p) for p in prefixos):
            return True
    return False


def acordo_st(cest: str, uf_origem: str, uf_destino: str, data: date) -> AcordoST | None:
    """Acordo de ST do segmento do CEST com as duas UFs signatárias (Conv. 142/18, cl. 2ª)."""
    for linha in _acordos():
        ufs = linha["ufs"].split("|")
        if (
            cest[:2] in linha["segmentos"].split("|")
            and uf_origem in ufs
            and uf_destino in ufs
            and leitor.vigente(linha, data)
            and not _excluido(linha["excecoes"], cest, uf_origem, uf_destino)
        ):
            proprio = uf_destino in linha["mva_destino_proprio"].split("|")
            mva = D(linha["mva"]) if linha["mva"] and not proprio else None
            return AcordoST(linha["codigo"], linha["ato"], linha["base"], mva, linha["fundamento"])
    return None
