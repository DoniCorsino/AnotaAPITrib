"""IBS/CBS no XML: as contas do próprio grupo, a base, o vItem e os totais (NT 2025.002-RTC v1.53).

'conta': o XML contra ele mesmo (UB35-10, UB54-10, UB54a-10, UB67-10, UB28-10, UB66-10, VB01-10, W35 a W60).
'aviso': a base de cálculo (UB16-10, "implementação futura") e o cClassTrib fora dos anexos da LC 214.

A Receita calcula o IBS/CBS no regime regular e no Simples; aqui não se chama a calculadora: só a aritmética
que a SEFAZ confere na autorização.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .. import tabelas
from ..modelos import ZERO, Regime, centavos, pct
from .base import TOLERANCIA
from .leitor import _dec, _grupo, _no, _txt

_QUATRO_CASAS = Decimal("0.0001")


def _soma(no, campos: list[str]) -> Decimal:
    return sum((_dec(no, c) or ZERO for c in campos), ZERO)


class IbsCbs:
    def _componente(self, n, grupo, nome: str, p_aliq: str, valor: str, base: Decimal | None):
        """vIBSUF, vIBSMun ou vCBS: base × alíquota (efetiva, se houver redução) − diferimento − devolução."""
        if grupo is None or base is None:
            return None
        aliquota = _dec(grupo, p_aliq)
        reducao = _no(grupo, "gRed")
        if reducao is not None:
            nominal, redutor, efetiva = aliquota, _dec(reducao, "pRedAliq"), _dec(reducao, "pAliqEfet")
            if None not in (nominal, redutor, efetiva) and _no(self.inf, "ide/gCompraGov") is None:
                esperada = (nominal * (1 - pct(redutor))).quantize(_QUATRO_CASAS, rounding=ROUND_HALF_UP)
                if abs(esperada - efetiva) > _QUATRO_CASAS:
                    self.anotar(
                        "conta", f"pAliqEfet ({nome})", efetiva, esperada, n, f"{nominal}% × (1 − {redutor}%)"
                    )
            aliquota = efetiva if efetiva is not None else aliquota
        informado = _dec(grupo, valor)
        if aliquota is None or informado is None:
            return informado
        esperado = (
            centavos(base * pct(aliquota)) - (_dec(grupo, "gDif/vDif") or ZERO) - (_dec(grupo, "gDevTrib/vDevTrib") or ZERO)
        )
        if abs(esperado - informado) > TOLERANCIA:
            self.anotar("conta", valor, informado, esperado, n, f"{base} × {aliquota}% − diferimento − devolução")
        return informado

    def ibscbs(self, n, det):
        grupo = _no(det, "imposto/IBSCBS")
        if grupo is None:
            return
        g = _no(grupo, "gIBSCBS")
        self._cclass_trib(n, det, grupo)
        if g is None:
            return
        base = _dec(g, "vBC")
        ibs_uf = self._componente(n, _no(g, "gIBSUF"), "IBS UF", "pIBSUF", "vIBSUF", base)
        ibs_mun = self._componente(n, _no(g, "gIBSMun"), "IBS Município", "pIBSMun", "vIBSMun", base)
        self._componente(n, _no(g, "gCBS"), "CBS", "pCBS", "vCBS", base)
        v_ibs = _dec(g, "vIBS")
        if v_ibs is not None and None not in (ibs_uf, ibs_mun):
            esperado = ibs_uf + ibs_mun
            if abs(esperado - v_ibs) > TOLERANCIA:
                self.anotar("conta", "vIBS", v_ibs, esperado, n, "vIBSUF + vIBSMun")
        self._base_ibscbs(n, det, base)

    def _base_ibscbs(self, n, det, base: Decimal | None):
        """UB16-10: o valor da operação sem os tributos por dentro. A NT marca a regra como implementação futura.

        Vale para o regime normal: no Simples (CRT 1, 2 e 4) a base é outra e o PIS/COFINS está no DAS.
        """
        if base is None or self.regime == Regime.SIMPLES:
            return
        prod, imposto = _no(det, "prod"), _no(det, "imposto")
        esperado = _soma(prod, ["vProd", "vFrete", "vSeg", "vOutro"]) + _soma(imposto, ["II/vII", "IS/vIS"])
        esperado -= _soma(prod, ["vDesc"])
        icms = _grupo(imposto, "ICMS")
        for caminho in ("PIS/*/vPIS", "COFINS/*/vCOFINS", "ICMSUFDest/vICMSUFDest", "ICMSUFDest/vFCPUFDest"):
            esperado -= _dec(imposto, caminho) or ZERO
        esperado -= _soma(icms, ["vICMS", "vFCP", "vICMSMono"])
        if abs(esperado - base) > TOLERANCIA:
            self.anotar(
                "aviso",
                "vBC (IBS/CBS)",
                base,
                esperado,
                n,
                "UB16-10: valor da operação menos ICMS, PIS, COFINS, FCP e DIFAL, mais IS (regra ainda sem data na NT)",
            )

    def _cclass_trib(self, n, det, grupo):
        ncm, informado = _txt(_no(det, "prod"), "NCM"), _txt(grupo, "cClassTrib")
        if not ncm or not informado:
            return
        sugeridos = [codigo for codigo, _ in tabelas.sugerir_cclass_trib(ncm, self.data)]
        if sugeridos and informado not in sugeridos:
            self.anotar(
                "aviso",
                "cClassTrib",
                informado,
                ", ".join(sugeridos),
                n,
                f"NCM {ncm} consta nos anexos da LC 214/2025: confira a classificação",
            )

    def valores_do_item(self, det) -> dict[str, Decimal]:
        imposto = _no(det, "imposto")
        g = _no(imposto, "IBSCBS/gIBSCBS")
        return {
            "vBC": _dec(g, "vBC") or ZERO,
            "vIBSUF": _dec(g, "gIBSUF/vIBSUF") or ZERO,
            "vIBSMun": _dec(g, "gIBSMun/vIBSMun") or ZERO,
            "vIBS": _dec(g, "vIBS") or ZERO,
            "vCBS": _dec(g, "gCBS/vCBS") or ZERO,
            "vIS": _dec(imposto, "IS/vIS") or ZERO,
            "vDifIBSUF": _dec(g, "gIBSUF/gDif/vDif") or ZERO,
            "vDifIBSMun": _dec(g, "gIBSMun/gDif/vDif") or ZERO,
            "vDifCBS": _dec(g, "gCBS/gDif/vDif") or ZERO,
            "vDevIBSUF": _dec(g, "gIBSUF/gDevTrib/vDevTrib") or ZERO,
            "vDevIBSMun": _dec(g, "gIBSMun/gDevTrib/vDevTrib") or ZERO,
            "vDevCBS": _dec(g, "gCBS/gDevTrib/vDevTrib") or ZERO,
        }

    def totais_ibscbs(self):
        """W03: cada total é a soma do campo correspondente dos itens."""
        itens = [self.valores_do_item(d) for d in self.dets]
        total = _no(self.inf, "total")
        grupo = _no(total, "IBSCBSTot")
        if grupo is not None:
            for caminho, chave in (
                ("vBCIBSCBS", "vBC"),
                ("gIBS/gIBSUF/vIBSUF", "vIBSUF"),
                ("gIBS/gIBSMun/vIBSMun", "vIBSMun"),
                ("gIBS/vIBS", "vIBS"),
                ("gCBS/vCBS", "vCBS"),
                ("gIBS/gIBSUF/vDif", "vDifIBSUF"),
                ("gIBS/gIBSMun/vDif", "vDifIBSMun"),
                ("gCBS/vDif", "vDifCBS"),
                ("gIBS/gIBSUF/vDevTrib", "vDevIBSUF"),
                ("gIBS/gIBSMun/vDevTrib", "vDevIBSMun"),
                ("gCBS/vDevTrib", "vDevCBS"),
            ):
                informado = _dec(grupo, caminho)
                esperado = sum((i[chave] for i in itens), ZERO)
                if informado is not None and abs(informado - esperado) > TOLERANCIA:
                    self.anotar("conta", caminho.rsplit("/", 1)[-1] + " (total)", informado, esperado, None, "soma dos itens")
        total_is = _dec(total, "ISTot/vIS")
        soma_is = sum((i["vIS"] for i in itens), ZERO)
        if total_is is not None and abs(total_is - soma_is) > TOLERANCIA:
            self.anotar("conta", "vIS (total)", total_is, soma_is, None, "soma dos itens")

    def vitem_e_vnftot(self):
        """VB01-10 e W60-10: de 2027 em diante o vItem soma vIBS, vCBS e vIS, e o vNFTot soma os vItem."""
        soma_futura = self.data >= date(2027, 1, 1)
        total_itens, tem_vitem = ZERO, False
        for det in self.dets:
            n = int(det.get("nItem"))
            informado = _dec(det, "vItem")
            if informado is None:
                continue
            tem_vitem = True
            prod, imposto = _no(det, "prod"), _no(det, "imposto")
            icms = _grupo(imposto, "ICMS")
            esperado = _soma(prod, ["vProd", "vFrete", "vSeg", "vOutro", "vServ"]) - _soma(prod, ["vDesc"])
            esperado += _soma(icms, ["vICMSST", "vFCPST", "vICMSMonoReten"])
            esperado += _soma(imposto, ["II/vII", "IPI/IPITrib/vIPI", "IPI/IPITrib/vIPIDevol"])
            if _txt(icms, "indDeduzDeson") == "1":
                esperado -= _soma(icms, ["vICMSDeson"])
            if soma_futura:
                valores = self.valores_do_item(det)
                esperado += valores["vIBS"] + valores["vCBS"] + valores["vIS"]
            if abs(esperado - informado) > TOLERANCIA:
                self.anotar(
                    "conta", "vItem", informado, esperado, n, "produtos − desconto + frete + seguro + outras + tributos por fora"
                )
            total_itens += informado
        v_nf_tot = _dec(_no(self.inf, "total"), "vNFTot")
        if v_nf_tot is not None and tem_vitem and abs(v_nf_tot - total_itens) > TOLERANCIA:
            self.anotar("conta", "vNFTot", v_nf_tot, total_itens, None, "W60-10: soma dos vItem")
