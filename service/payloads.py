"""Formato de cada calculadora da Receita: monta o que ela recebe e lê o que ela devolve.

Entrada de IBS/CBS no item da nota (bloco `ibs_cbs`):
  regime regular: cst, cclass_trib e, a partir de 2027, aliquotas_nominais {cbs, ibs_estadual, ibs_municipal}
  Simples:        cclass_trib, c_ativ_sn, p_ibs_sn, p_cbs_sn
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

ZERO = Decimal(0)
_CENTAVOS = Decimal("0.01")


CODIGOS = {
    "municipio": "SVC-101",
    "cst": "SVC-102",
    "cclass_trib": "SVC-103",
    "aliquotas_nominais": "SVC-104",
    "c_ativ_sn": "SVC-105",
    "p_ibs_sn": "SVC-106",
    "p_cbs_sn": "SVC-107",
}


class EntradaInvalida(ValueError):
    """Um código por campo (SVC-1xx), com o caminho do campo no JSON de entrada."""

    def __init__(
        self, mensagem: str, codigo: str = "SVC-100", pointer: str | None = None
    ):
        super().__init__(mensagem)
        self.codigo, self.pointer = codigo, pointer


def _dec(valor) -> Decimal:
    return Decimal(str(valor)) if valor not in (None, "") else ZERO


def _bloco(item: dict, campo: str, n: int):
    valor = (item.get("ibs_cbs") or {}).get(campo)
    if valor in (None, ""):
        raise EntradaInvalida(
            f"ibs_cbs.{campo} é obrigatório no item {n}",
            CODIGOS[campo],
            f"#/itens/{n - 1}/ibs_cbs/{campo}",
        )
    return valor


def _exportacao(nota: dict) -> bool:
    return str(nota["destinatario"].get("uf", "")).upper() == "EX"


def _ano(nota: dict) -> int:
    return date.fromisoformat(nota["data"]).year


# ---------- regime regular ----------


def montar_regular(nota: dict, legado: dict) -> dict:
    """A base de cálculo vai como componentes: a calculadora aplica a vigência de cada um (PIS/COFINS só em 2026)."""
    if not nota.get("municipio"):
        raise EntradaInvalida(
            "municipio (código IBGE) é obrigatório para o regime regular",
            CODIGOS["municipio"],
            "#/municipio",
        )
    ano = _ano(nota)
    itens = []
    for n, (item, resultado) in enumerate(
        zip(nota["itens"], legado["itens"], strict=True), 1
    ):
        t = resultado["tributos"]

        def valor(nome, t=t):
            return _dec(t[nome]["valor"]) if nome in t else None

        componentes = {
            "vProd": _dec(item["valor"]),
            "vFrete": _dec(item.get("frete")),
            "vSeg": _dec(item.get("seguro")),
            "vOutro": _dec(item.get("outras")),
            "vDesc": _dec(item.get("desconto")),
            "vPIS": valor("PIS"),
            "vCOFINS": valor("COFINS"),
            "vICMS": valor("ICMS"),
            "vFCP": valor("FCP"),
            "vICMSUFDest": valor("DIFAL"),
            "vFCPUFDest": valor("FCP_DIFAL"),
        }
        saida = {
            "numero": n,
            "ncm": item["ncm"],
            "cst": _bloco(item, "cst", n),
            "cClassTrib": _bloco(item, "cclass_trib", n),
            "gComponentesBC": {k: v for k, v in componentes.items() if v is not None},
        }
        if ano >= 2027:  # antes disso a Receita proíbe o campo
            nominais = _bloco(item, "aliquotas_nominais", n)
            faltam = [
                c
                for c in ("cbs", "ibs_estadual", "ibs_municipal")
                if nominais.get(c) in (None, "")
            ]
            if faltam:
                raise EntradaInvalida(
                    f"ibs_cbs.aliquotas_nominais.{faltam[0]} é obrigatório no item {n}",
                    CODIGOS["aliquotas_nominais"],
                    f"#/itens/{n - 1}/ibs_cbs/aliquotas_nominais/{faltam[0]}",
                )
            saida["aliquotasNominais"] = {
                "cbs": _dec(nominais["cbs"]),
                "ibsEstadual": _dec(nominais["ibs_estadual"]),
                "ibsMunicipal": _dec(nominais["ibs_municipal"]),
            }
        itens.append(saida)
    return {
        "id": uuid.uuid4().hex,
        "versao": "1.0.0",
        "dhFatoGerador": f"{nota['data']}T00:00:00-03:00",
        "municipio": int(nota["municipio"]),
        # IBS é do destino (LC 214): UF do destinatário. Exportação não tem UF no Brasil: vale a do emitente
        "uf": (nota["emitente"] if _exportacao(nota) else nota["destinatario"])[
            "uf"
        ].upper(),
        "tpDoc": 55,
        "itens": itens,
    }


def ler_regular(resposta: dict) -> list[dict]:
    saida = []
    for obj in resposta.get("objetos", []):
        grupo = ((obj.get("tribCalc") or {}).get("IBSCBS") or {}).get("gIBSCBS") or {}
        item = {
            "estado": obj.get("estadoItem"),
            "erros": obj.get("erros", []),
            "oficial": obj.get("tribCalc"),
        }
        if not grupo and item["estado"] in ("CALCULADO", "CALCULO_SIMULADO"):
            # imunidade, não incidência, exportação: a Receita não devolve o grupo gIBSCBS
            item |= {
                "base_calculo": None,
                "cbs": {"aliquota": None, "valor": "0.00"},
                "ibs": {"valor": "0.00"},
            }
        if grupo:
            uf, mun, cbs = (
                grupo.get("gIBSUF", {}),
                grupo.get("gIBSMun", {}),
                grupo.get("gCBS", {}),
            )
            item |= {
                "base_calculo": grupo.get("vBC"),
                "cbs": {
                    "aliquota": (cbs.get("gRed") or {}).get(
                        "pAliqEfet", cbs.get("pCBS")
                    ),
                    "valor": cbs.get("vCBS"),
                },
                "ibs_uf": {
                    "aliquota": (uf.get("gRed") or {}).get(
                        "pAliqEfet", uf.get("pIBSUF")
                    ),
                    "valor": uf.get("vIBSUF"),
                },
                "ibs_mun": {
                    "aliquota": (mun.get("gRed") or {}).get(
                        "pAliqEfet", mun.get("pIBSMun")
                    ),
                    "valor": mun.get("vIBSMun"),
                },
                "ibs": {"valor": grupo.get("vIBS")},
            }
        saida.append(item)
    return saida


# ---------- Simples Nacional ----------


def montar_simples(nota: dict, legado: dict) -> dict:
    """Base do Simples: o valor da operação que o tributos-br devolve. ICMS, PIS e COFINS não se subtraem."""
    itens = []
    for n, (item, resultado) in enumerate(
        zip(nota["itens"], legado["itens"], strict=True), 1
    ):
        base = _dec(resultado["valor_operacao"])
        itens.append(
            {
                "numero": n,
                "cAtivSN": str(_bloco(item, "c_ativ_sn", n)),
                "cClassTrib": _bloco(item, "cclass_trib", n),
                "ncm": item["ncm"],
                "baseCalculo": str(base.quantize(_CENTAVOS)),
                "valorImpostoSeletivo": "0.00",
                "pIBSSN": str(_bloco(item, "p_ibs_sn", n)),
                "pCBSSN": str(_bloco(item, "p_cbs_sn", n)),
            }
        )
    return {
        "id": uuid.uuid4().hex,
        "versao": "2.0.0",
        "data": nota["data"],
        "tpDoc": "55",
        "CRT": str(nota["emitente"].get("crt", "1")),
        "itens": itens,
    }


def ler_simples(resposta: dict) -> list[dict]:
    saida = []
    for obj in resposta.get("objetos", []):
        t = obj.get("tribCalc") or {}
        item = {
            "estado": obj.get("estadoItem"),
            "erros": obj.get("erros", []),
            "oficial": t,
        }
        if "vBC" in t:
            item |= {
                "base_calculo": t.get("vBC"),
                "cbs": {"aliquota": t.get("pCBSSN"), "valor": t.get("vCBSSN")},
                "ibs": {"aliquota": t.get("pIBSSN"), "valor": t.get("vIBSSN")},
            }
        saida.append(item)
    return saida
