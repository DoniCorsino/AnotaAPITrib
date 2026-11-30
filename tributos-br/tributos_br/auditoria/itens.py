"""Item da nota para o recálculo: benefício, alíquota própria, CEST e ST entre UFs."""

from __future__ import annotations

from decimal import Decimal

from .. import tabelas
from ..modelos import ZERO, Beneficio, Item, MonofasicoICMS, Regime, Tratamento
from .leitor import _dec, _grupo, _no, _txt

_SEM_PIS_COFINS = {"04": "monofasico", "06": "aliquota_zero", "07": "isenta", "09": "suspensao"}


class Itens:
    def st_interestadual(self, n, cest, icms):
        """A MVA vem da nota; aqui só se a ST cabe, pelo acordo entre as UFs (Conv. 142/18, cl. 2ª)."""
        revenda = self.destinatario.contribuinte_icms and not self.consumidor_final
        if self.uf_emit == self.uf_dest or not revenda:
            return
        acordo = tabelas.acordo_st(cest, self.uf_emit, self.uf_dest, self.data)
        tem_st = _dec(icms, "vICMSST") is not None
        if acordo and not tem_st:
            self.anotar(
                "regra",
                "vICMSST",
                None,
                None,
                n,
                f"ST devida pelo {acordo.ato} entre {self.uf_emit} e {self.uf_dest} e ausente na nota",
            )
        elif tem_st and not acordo:
            self.anotar(
                "aviso",
                "vICMSST",
                _dec(icms, "vICMSST"),
                None,
                n,
                f"sem acordo de ST entre {self.uf_emit} e {self.uf_dest} para o CEST {cest}: "
                "confira termo de acordo ou regime especial",
            )

    def item(self, det) -> Item:
        n = int(det.get("nItem"))
        prod, imposto = _no(det, "prod"), _no(det, "imposto")
        icms = _grupo(imposto, "ICMS")
        ncm, cest = _txt(prod, "NCM"), _txt(prod, "CEST")
        if cest:
            try:
                tabelas.conferir_cest(cest, ncm)
            except ValueError as erro:
                self.anotar("regra", "CEST", cest, None, n, str(erro))
            self.st_interestadual(n, cest, icms)
        beneficio = _beneficio(icms, _txt(prod, "cBenef"))
        return Item(
            icms_monofasico=_monofasico(icms),
            st_anterior=icms is not None and icms.tag in ("ICMS60", "ICMSSN500"),
            ncm=ncm,
            valor=_dec(prod, "vProd"),
            origem=int(_txt(icms, "orig") or 0),
            frete=_dec(prod, "vFrete") or ZERO,
            seguro=_dec(prod, "vSeg") or ZERO,
            outras=_dec(prod, "vOutro") or ZERO,
            desconto=_dec(prod, "vDesc") or ZERO,
            beneficio=beneficio,
            pis_cofins=_SEM_PIS_COFINS.get(_txt(_grupo(imposto, "PIS"), "CST")),
            aliquota_icms=self.aliquota_propria(n, imposto, icms, ncm),
        )

    def aliquota_propria(self, n, imposto, icms, ncm) -> Decimal | None:
        """Alíquota interna que difere da do produto (ou da modal): aceita da nota, com aviso."""
        if self.regime == Regime.SIMPLES:
            return None
        if self.uf_emit == self.uf_dest:
            informada, uf = _dec(icms, "pICMS"), self.uf_emit
        else:
            informada, uf = _dec(imposto, "ICMSUFDest/pICMSUFDest"), self.uf_dest
        if informada is None or informada == 0:
            return None
        produto = tabelas.aliquota_produto(uf, ncm, self.data, final=self.consumidor_final)
        esperada = produto.aliquota if produto else tabelas.dados_uf(uf, self.data).aliquota_interna
        if informada == esperada:
            return None
        if produto:
            detalhe = f"{uf} tem {esperada}% para este NCM ({produto.fundamento})"
        else:
            detalhe = f"diferente da modal de {uf}: confira se o produto tem alíquota própria"
        self.anotar("aviso", "alíquota interna", informada, esperada, n, detalhe)
        return informada


def _monofasico(icms) -> MonofasicoICMS | None:
    """Grupos de ICMS monofásico da NF-e: a quantidade e a ad rem vêm da nota, só a conta é conferida."""
    if icms is None or icms.tag not in ("ICMS02", "ICMS15", "ICMS61"):
        return None
    if icms.tag == "ICMS61":
        quantidade, ad_rem, cst = _dec(icms, "qBCMonoRet"), _dec(icms, "adRemICMSRet"), "61"
    else:
        quantidade, ad_rem, cst = _dec(icms, "qBCMono"), _dec(icms, "adRemICMS"), "02"
    return MonofasicoICMS(quantidade or ZERO, ad_rem or ZERO, cst)


def _beneficio(icms, cbenef: str | None) -> Beneficio | None:
    if icms is None:
        return None
    cst = _txt(icms, "CST")
    if (reducao := _dec(icms, "pRedBC")) is not None and reducao > 0:
        return Beneficio(Tratamento.REDUCAO_BASE, reducao, cbenef, "redução informada na nota")
    if cst in ("40", "41"):
        return Beneficio(
            Tratamento.ISENCAO if cst == "40" else Tratamento.NAO_TRIBUTADA,
            cbenef=cbenef,
            fundamento="tratamento informado na nota",
        )
    if cst == "51" and (diferido := _dec(icms, "pDif")) is not None:
        return Beneficio(Tratamento.DIFERIMENTO, diferido, cbenef, "diferimento informado na nota")
    return None
