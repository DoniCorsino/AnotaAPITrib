"""Lê os CSVs de app/dados por data de vigência: alíquotas, benefícios, MVA, ST, monofásico e cClassTrib."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache

from app.comum import leitor, prefixos_ncm
from app.comum.dominio import D


def _ler(nome: str) -> list[dict[str, str]]:
    # as listas de NCM são de mais de um tributo e moram em app/comum/dados/listas
    return leitor.ler("app.comum" if nome.startswith("listas/") else "app", nome)


_vigente = leitor.vigente


@lru_cache(maxsize=1)
def _cest() -> dict[str, tuple[str, ...]]:
    tabela: dict[str, list[str]] = {}
    for linha in _ler("cest.csv"):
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
    return _ler("mva.csv")


def mva(uf_destino: str, ncm: str, cest: str | None, data: date) -> tuple[Decimal, str] | None:
    """MVA original por UF de destino e CEST."""
    candidatas = []
    for linha in _mva():
        if linha["uf"] != uf_destino or not _vigente(linha, data):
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


@dataclass(frozen=True)
class ClassTrib:
    cst: str
    codigo: str
    nome: str
    tipo: str  # Padrão | Sem alíquota | Fixa | Uniforme...
    red_ibs: Decimal
    red_cbs: Decimal
    anexo: int | None  # anexo da LC 214 com a lista de NCMs
    fundamento: str


@lru_cache(maxsize=1)
def _cclass() -> dict[str, list[dict[str, str]]]:
    tabela: dict[str, list[dict[str, str]]] = {}
    for linha in _ler("cclass_trib.csv"):
        tabela.setdefault(linha["cclass_trib"], []).append(linha)
    return tabela


def cclass_trib(codigo: str, data: date) -> ClassTrib:
    """IT 2025.002. ValueError se não existe, não vale na data ou não é de NF-e."""
    linhas = _cclass().get(codigo)
    if not linhas:
        raise ValueError(f"cClassTrib {codigo} não existe")
    linha = next((x for x in linhas if _vigente(x, data)), None)
    if linha is None:
        raise ValueError(f"cClassTrib {codigo} sem vigência em {data:%d/%m/%Y}")
    if linha["nfe"] != "1":
        raise ValueError(f"cClassTrib {codigo} não é usado em NF-e")
    fundamento = f"LC 214/2025, {linha['fundamento']}" if linha["fundamento"] else "LC 214/2025"
    return ClassTrib(
        linha["cst"],
        codigo,
        linha["nome"],
        linha["tipo"],
        D(linha["p_red_ibs"]),
        D(linha["p_red_cbs"]),
        int(linha["anexo"]) if linha["anexo"] else None,
        fundamento,
    )


def no_anexo_lc214(anexo: int, ncm: str) -> bool:
    """Exceção ("!0709 5" para "exceto ... 0709.5") vence a inclusão mais genérica."""
    codigos = leitor.lista_ncms(f"lc214_anexo_{anexo}")
    if any(ncm.startswith(c[1:]) for c in codigos if c.startswith("!")):
        return False
    return any(ncm.startswith(c) for c in codigos if not c.startswith("!"))


def sugerir_cclass_trib(ncm: str, data: date) -> list[tuple[str, str]]:
    """cClassTrib de NF-e cujo anexo da LC 214 lista o NCM."""
    saida = []
    for codigo, linhas in _cclass().items():
        linha = next((x for x in linhas if _vigente(x, data)), None)
        if linha and linha["nfe"] == "1" and linha["anexo"] and no_anexo_lc214(int(linha["anexo"]), ncm):
            saida.append((codigo, linha["nome"]))
    return saida


@dataclass(frozen=True)
class AcordoST:
    codigo: str
    ato: str
    base: str  # mva | preco (PMPF, preço sugerido)
    mva: Decimal | None  # a do próprio ato; None quando vale a legislação do destino
    fundamento: str


@lru_cache(maxsize=1)
def _acordos() -> list[dict[str, str]]:
    return _ler("st_acordos.csv")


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
            and _vigente(linha, data)
            and not _excluido(linha["excecoes"], cest, uf_origem, uf_destino)
        ):
            proprio = uf_destino in linha["mva_destino_proprio"].split("|")
            mva = D(linha["mva"]) if linha["mva"] and not proprio else None
            return AcordoST(linha["codigo"], linha["ato"], linha["base"], mva, linha["fundamento"])
    return None


