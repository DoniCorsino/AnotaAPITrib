"""'conta': o XML contra ele mesmo (vICMS ≠ vBC × pICMS)."""

from __future__ import annotations

from ..modelos import ZERO, centavos, pct
from .base import TOLERANCIA
from .leitor import _dec, _grupo, _no


class Contas:
    def conta(self, n, campo, base, aliquota, valor):
        if None in (base, aliquota, valor):
            return
        esperado = centavos(base * pct(aliquota))
        if abs(esperado - valor) > TOLERANCIA:
            self.anotar("conta", campo, valor, esperado, n, f"{base} × {aliquota}%")

    def conta_ad_rem(self, n, campo, quantidade, ad_rem, valor):
        """ICMS monofásico: quantidade × alíquota ad rem (R$ por unidade)."""
        if None in (quantidade, ad_rem, valor):
            return
        esperado = centavos(quantidade * ad_rem)
        if abs(esperado - valor) > TOLERANCIA:
            self.anotar("conta", campo, valor, esperado, n, f"{quantidade} × R$ {ad_rem} por unidade")

    def contas_monofasico(self, n, icms):
        """ICMS02, ICMS15 (próprio e retenção) e ICMS61 (cobrado anteriormente)."""
        self.conta_ad_rem(n, "vICMSMono", _dec(icms, "qBCMono"), _dec(icms, "adRemICMS"), _dec(icms, "vICMSMono"))
        if _dec(icms, "pRedAdRem") is None:  # com redução da ad rem a conta muda: só confere sem ela
            self.conta_ad_rem(
                n,
                "vICMSMonoReten",
                _dec(icms, "qBCMonoReten"),
                _dec(icms, "adRemICMSReten"),
                _dec(icms, "vICMSMonoReten"),
            )
        self.conta_ad_rem(
            n, "vICMSMonoRet", _dec(icms, "qBCMonoRet"), _dec(icms, "adRemICMSRet"), _dec(icms, "vICMSMonoRet")
        )

    def contas(self, n, det):
        imposto = _no(det, "imposto")
        icms = _grupo(imposto, "ICMS")
        if icms is not None and icms.tag in ("ICMS02", "ICMS15", "ICMS61"):
            self.contas_monofasico(n, icms)
        elif icms is not None:
            operacao = _dec(icms, "vICMSOp")
            campo, valor = ("vICMSOp", operacao) if operacao is not None else ("vICMS", _dec(icms, "vICMS"))
            self.conta(n, campo, _dec(icms, "vBC"), _dec(icms, "pICMS"), valor)
            self.conta(n, "vFCP", _dec(icms, "vBC"), _dec(icms, "pFCP"), _dec(icms, "vFCP"))
            self.conta_st(n, det, icms)
        ipi = _no(imposto, "IPI/IPITrib")
        self.conta(n, "vIPI", _dec(ipi, "vBC"), _dec(ipi, "pIPI"), _dec(ipi, "vIPI"))
        for nome in ("PIS", "COFINS"):
            g = _grupo(imposto, f"{nome}")
            self.conta(n, f"v{nome}", _dec(g, "vBC"), _dec(g, f"p{nome}"), _dec(g, f"v{nome}"))
        destino = _no(imposto, "ICMSUFDest")
        if destino is not None:
            self.conta(
                n,
                "vFCPUFDest",
                _dec(destino, "vBCFCPUFDest") or _dec(destino, "vBCUFDest"),
                _dec(destino, "pFCPUFDest"),
                _dec(destino, "vFCPUFDest"),
            )

    def conta_st(self, n, det, icms):
        base_st, mva, aliquota_st, valor_st = (_dec(icms, f"{c}") for c in ("vBCST", "pMVAST", "pICMSST", "vICMSST"))
        if None in (base_st, aliquota_st, valor_st):
            return
        if mva is not None:
            prod = _no(det, "prod")
            valor = sum((_dec(prod, f"{c}") or ZERO for c in ("vProd", "vFrete", "vSeg", "vOutro")), ZERO)
            valor += _dec(det, "imposto/IPI/IPITrib/vIPI") or ZERO
            valor -= _dec(prod, "vDesc") or ZERO
            esperado = centavos(valor * (1 - pct(_dec(icms, "pRedBCST") or ZERO)) * (1 + pct(mva)))
            if abs(esperado - base_st) > TOLERANCIA:
                self.anotar("conta", "vBCST", base_st, esperado, n, f"(produto + IPI) × (1 + {mva}%)")
        proprio = _dec(icms, "vICMS") or ZERO
        esperado = max(centavos(base_st * pct(aliquota_st)) - proprio, ZERO)
        if abs(esperado - valor_st) > TOLERANCIA:
            self.anotar("conta", "vICMSST", valor_st, esperado, n, f"{base_st} × {aliquota_st}% − {proprio}")
