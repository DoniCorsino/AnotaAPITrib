"""Tabelas do ICMS: alíquota por produto (regras de UF para um NCM) e benefícios fiscais, por data de vigência.

Para atualizar: edite dados/aliquotas_produto.csv e dados/beneficios.csv. Alíquota interna de UF: comum/dados/ufs.csv.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache

from app.comum import leitor, prefixos_ncm
from app.comum.dominio import D, Tratamento


@dataclass(frozen=True)
class Regra:
    codigo: str
    tratamento: Tratamento
    percentual: Decimal
    cbenef: str | None
    fundamento: str


@lru_cache(maxsize=1)
def _beneficios() -> list[dict[str, str]]:
    return leitor.ler("app.tributos.icms", "beneficios.csv")


def _ncms_da_regra(linha: dict[str, str]) -> tuple[str, ...]:
    """Vazio: o ato descreve o produto sem NCM."""
    campo = linha["ncm"]
    if campo.startswith("@"):
        return leitor.lista_ncms(campo[1:])
    return tuple(p for p in campo.split("|") if p)


def regra(codigo: str, ncm: str, uf_origem: str, uf_destino: str, aliquota: Decimal, data: date) -> Regra:
    """Benefício declarado por quem emite.

    Só ele sabe se as condições do ato se cumprem (destinação, registro no MAPA, descrição exata); aqui só se recusa
    o que comprovadamente não cabe.
    """
    linhas = [linha for linha in _beneficios() if linha["codigo"] == codigo]
    if not linhas:
        raise ValueError(f"benefício desconhecido: {codigo!r}")
    operacao = "interestadual" if uf_origem != uf_destino else "interna"
    motivos = []
    for linha in linhas:
        if linha["uf"] not in ("*", uf_origem):
            motivos.append(f"só vale em {linha['uf']}")
        elif linha["operacao"] not in ("qualquer", operacao):
            motivos.append(f"só vale em operação {linha['operacao']}")
        elif linha["aliquota"] and D(linha["aliquota"]) != aliquota:
            motivos.append(f"faixa da alíquota de {linha['aliquota']}%")
        elif not leitor.vigente(linha, data):
            motivos.append(f"vigência {linha['vigencia_inicio']} a {linha['vigencia_fim'] or 'indeterminada'}")
        elif not prefixos_ncm.cobre(_ncms_da_regra(linha), ncm):
            motivos.append(f"NCM {ncm} fora da lista da regra")
        else:
            return Regra(
                codigo,
                Tratamento(linha["tratamento"]),
                _percentual(linha, aliquota),
                linha["cbenef"] or None,
                linha["fundamento"],
            )
    raise ValueError(f"benefício {codigo} não se aplica: " + "; ".join(dict.fromkeys(motivos)))


def _percentual(linha: dict[str, str], aliquota: Decimal) -> Decimal:
    if not linha["carga"]:
        return D(linha["percentual"] or 0)
    # carga efetiva -> redução de base
    carga = D(linha["carga"])
    if carga >= aliquota:
        return Decimal(0)
    return ((1 - carga / aliquota) * 100).quantize(Decimal("0.0001"))


def sugerir(ncm: str, data: date) -> list[tuple[str, str, str]]:
    """(código, descrição, critério). 'ncm': casou na lista do ato; 'descricao': só lendo o ato."""
    vistos: dict[str, tuple[str, str]] = {}
    for linha in _beneficios():
        prefixos = _ncms_da_regra(linha)
        if leitor.vigente(linha, data) and prefixos_ncm.cobre(prefixos, ncm):
            vistos.setdefault(linha["codigo"], (linha["descricao"], "ncm" if prefixos else "descricao"))
    return sorted(((c, d, k) for c, (d, k) in vistos.items()), key=lambda x: x[2] != "ncm")


@dataclass(frozen=True)
class AliquotaProduto:
    aliquota: Decimal
    fcp: Decimal | None  # None: vale o FCP geral da UF
    condicao: str  # o que o NCM sozinho não decide
    fundamento: str


@lru_cache(maxsize=1)
def _aliquotas_produto() -> list[dict[str, str]]:
    return leitor.ler("app.tributos.icms", "aliquotas_produto.csv")


def aliquota_produto(uf: str, ncm: str, data: date, final: bool = False) -> AliquotaProduto | None:
    """Alíquota interna própria do produto na UF.

    `final`: venda a consumidor final (ou ST que leva a ele). Há UF em que a alíquota muda com isso (PR) e
    adicional de fundo que só vale aí (FECOEP/SP, FEM/MG, FECOP/PR). Prefixo mais longo vence; no empate, a
    linha específica do destinatário.
    """
    contexto = "final" if final else "nao_final"
    candidatas = []
    for linha in _aliquotas_produto():
        if linha["uf"] != uf or linha["destinatario"] not in ("", contexto) or not leitor.vigente(linha, data):
            continue
        if any(ncm.startswith(e) for e in filter(None, linha["excecoes"].split("|"))):
            continue
        prefixo = max((p for p in linha["ncm"].split("|") if p and ncm.startswith(p)), key=len, default=None)
        if prefixo:
            candidatas.append((len(prefixo), bool(linha["destinatario"]), linha))
    if not candidatas:
        return None
    linha = max(candidatas, key=lambda c: c[:2])[2]
    return AliquotaProduto(
        D(linha["aliquota"]), D(linha["fcp"]) if linha["fcp"] else None, linha["condicao"], linha["fundamento"]
    )
