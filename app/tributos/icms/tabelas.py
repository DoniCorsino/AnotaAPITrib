"""Tabelas do ICMS: alíquota por produto (regras de UF para um NCM) e benefícios fiscais, por data de vigência.

Para atualizar: edite dados/aliquotas_produto.csv e dados/beneficios.csv. Alíquota interna de UF: comum/dados/ufs.csv.

Camada: Tributo ICMS. Responde: de onde vêm os benefícios fiscais de ICMS.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache

from app.comum import leitor, prefixos_ncm
from app.comum.dominio import D, Tratamento

# cBenef do benefício que a API já conhece, por UF: venda para a ZFM = "Isenção - ZONA FRANCA DE MANAUS"
# (Tabela cBenef SP v20260901, Artigo 084 do Anexo I do RICMS). Os demais benefícios dependem do dispositivo legal
# que o emitente invoca: ficam para `candidatos_cbenef`.
CBENEF_ZFM = {"SP": "SP010840"}
UFS_COM_TABELA_CBENEF = ("SP",)
_ORDEM_RELEVANCIA = {"ncm": 0, "especifico": 1, "generico": 2}
# cBenef dos benefícios de beneficios.csv, por (UF do emitente, código do benefício). Cada par foi conferido no RICMS-SP
# (legislacao.fazenda.sp.gov.br): Anexo II, art. 9 (60%) e art. 10 (30%) citam o Conv. ICMS 100/97 (cl. 1ª e 2ª);
# art. 12 cita os Anexos I e II do Conv. ICMS 52/91. conv100_97_cl3a não tem artigo próprio conferido: fica sem código.
CBENEF_DO_BENEFICIO = {
    ("SP", "conv100_97_cl1"): "SP020090",
    ("SP", "conv100_97_cl2"): "SP020100",
    ("SP", "conv52_91_anexo_i"): "SP020120",
    ("SP", "conv52_91_anexo_ii"): "SP020120",
}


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
                linha["cbenef"] or CBENEF_DO_BENEFICIO.get((uf_origem, codigo)),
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




@lru_cache(maxsize=1)
def _base_ibs_cbs() -> list[dict[str, str]]:
    return leitor.ler("app.tributos.icms", "base_ibs_cbs.csv")


@lru_cache(maxsize=1)
def _cbenef() -> list[dict[str, str]]:
    return leitor.ler("app.tributos.icms", "cbenef.csv")


def _ncms_citados(linha: dict[str, str]) -> list[str]:
    """NCMs (ou posições) que o texto da linha cita, só dígitos: `7403.11.00` vira `74031100`."""
    texto = f"{linha['descricao']} {linha['observacao']}"
    return [m.replace(".", "") for m in re.findall(r"(?<![\d./-])\d{4}(?:\.\d{2}(?:\.\d{2})?)?(?![\d-])", texto)]


def _relevancia(linha: dict[str, str], ncm: str | None) -> str:
    """`ncm`: o texto cita o NCM (ou a posição dele); `generico`: código que serve a qualquer produto; `especifico`: o resto."""
    if ncm and any(ncm.startswith(c) for c in _ncms_citados(linha)):
        return "ncm"
    if linha["cbenef"].startswith("SP099"):
        return "generico"
    return "especifico"


def candidatos_cbenef(
    uf: str, cst: str | None = None, simples: bool | None = None, busca: str | None = None, ncm: str | None = None
) -> list[dict]:
    """Códigos de benefício fiscal da tabela oficial da UF, filtrados por CST, Simples Nacional e texto.

    A tabela é por dispositivo legal, não por NCM: quem escolhe o código é o emitente, a partir do benefício que invoca.
    """
    uf = uf.upper()
    if uf not in UFS_COM_TABELA_CBENEF:
        raise ValueError(f"tabela de cBenef de {uf} ainda não carregada (disponível: {', '.join(UFS_COM_TABELA_CBENEF)})")
    ncm = ncm.replace(".", "").strip() if ncm else None
    achados = []
    for linha in _cbenef():
        if linha["uf"] != uf:
            continue
        if cst and cst not in linha["cst"].split("|"):
            continue
        if simples is not None and bool(linha["simples"]) != simples:
            continue
        texto = f"{linha['cbenef']} {linha['dispositivo']} {linha['descricao']}".lower()
        if busca and busca.lower() not in texto:
            continue
        achados.append(
            {
                "cbenef": linha["cbenef"],
                "cst": linha["cst"].split("|"),
                "simples": bool(linha["simples"]),
                "dispositivo": linha["dispositivo"],
                "descricao": linha["descricao"],
                "observacao": linha["observacao"],
                "relevancia": _relevancia(linha, ncm),
            }
        )
    return sorted(achados, key=lambda a: _ORDEM_RELEVANCIA[a["relevancia"]])


def inclui_ibs_cbs(uf: str, tributo: str, data: date) -> bool:
    """A UF põe o IBS/CBS na base deste tributo (`icms_proprio`, `icms_st` ou `difal`) na data."""
    return any(linha["uf"] == uf and linha[tributo] == "sim" and leitor.vigente(linha, data) for linha in _base_ibs_cbs())
