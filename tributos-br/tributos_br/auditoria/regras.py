"""'regra': o recálculo pela legislação contra o que veio na nota."""

from __future__ import annotations

from ..modelos import ZERO, Item, Regime
from .leitor import _dec, _grupo, _no, _txt

_CST_COM_ST = {"00": "10", "20": "70", "40": "30", "41": "30", "102": "202", "101": "201"}


class Regras:
    def regras(self, n, det, item: Item, t: dict):
        imposto = _no(det, "imposto")
        icms = _grupo(imposto, "ICMS")
        tem_st = _dec(icms, "vICMSST") is not None
        if "ICMS" in t and self.regime != Regime.SIMPLES:
            e = t["ICMS"]
            self.comparar(n, "pICMS", _dec(icms, "pICMS"), e.aliquota, e.fundamento, ZERO)
            self.comparar(n, "vBC", _dec(icms, "vBC"), e.base, e.fundamento)
            self.comparar(n, "vICMS", _dec(icms, "vICMS"), e.valor, e.fundamento)
            self.comparar(
                n,
                "vFCP",
                _dec(icms, "vFCP"),
                t["FCP"].valor if "FCP" in t else None,
                t["FCP"].fundamento if "FCP" in t else "FCP não devido",
            )
        if "ICMS_MONO" in t:
            self.comparar(n, "vICMSMono", _dec(icms, "vICMSMono"), t["ICMS_MONO"].valor, t["ICMS_MONO"].fundamento)
        cst = _txt(icms, "CST") or _txt(icms, "CSOSN")
        esperado = t["ICMS"].cst
        if tem_st:
            esperado = _CST_COM_ST.get(esperado, esperado)
        if cst and esperado and cst != esperado:
            detalhe = t["ICMS"].fundamento
            if cst in ("101", "201") and not _dec(icms, "pCredSN"):
                detalhe = "CSOSN com crédito, mas pCredSN zerado: sem alíquota informada não há crédito (LC 123, art. 23, §4º)"
            self.anotar("regra", "CST" if len(cst) == 2 else "CSOSN", cst, esperado, n, detalhe)

        if "IPI" in t and t["IPI"].valor:
            self.comparar(n, "pIPI", _dec(imposto, "IPI/IPITrib/pIPI"), t["IPI"].aliquota, t["IPI"].fundamento, ZERO)

        for nome in ("PIS", "COFINS"):
            if nome not in t:
                continue  # extintos a partir de 2027
            g, e = _grupo(imposto, nome), t[nome]
            if self.regime == Regime.SIMPLES:
                # ERP costuma preencher vBC com alíquota zero no PISOutr: no Simples só o valor importa
                self.comparar(n, f"v{nome}", _dec(g, f"v{nome}"), ZERO, e.fundamento)
                continue
            base = _dec(g, "vBC")
            if base is not None and base == item.valor_operacao and e.base != base:
                self.anotar(
                    "aviso",
                    f"vBC ({nome})",
                    base,
                    e.base,
                    n,
                    "ICMS dentro da base: a exclusão é direito do contribuinte (STF, Tema 69)",
                )
                continue
            if base is not None and base == item.valor_operacao - (_dec(icms, "vICMS") or ZERO) != e.base:
                continue  # coerente com o ICMS da nota: a divergência já foi apontada no ICMS
            self.comparar(n, f"p{nome}", _dec(g, f"p{nome}"), e.aliquota, e.fundamento, ZERO)
            self.comparar(n, f"v{nome}", _dec(g, f"v{nome}"), e.valor, e.fundamento)

        destino = _no(imposto, "ICMSUFDest")
        if "DIFAL" in t or destino is not None:
            e = t.get("DIFAL")
            detalhe = e.fundamento if e else "DIFAL não devido nesta operação"
            self.comparar(n, "vBCUFDest", _dec(destino, "vBCUFDest"), e.base if e else None, detalhe)
            self.comparar(n, "vICMSUFDest", _dec(destino, "vICMSUFDest"), e.valor if e else None, detalhe)
            f = t.get("FCP_DIFAL")
            self.comparar(n, "vFCPUFDest", _dec(destino, "vFCPUFDest"), f.valor if f else None, detalhe)
