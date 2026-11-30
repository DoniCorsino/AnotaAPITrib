"""Estado da auditoria e os comparadores que as regras usam."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from ..modelos import ZERO, Participante, Regime
from .leitor import _dec, _grupo, _no, _txt
from .relatorio import Achado, Relatorio

TOLERANCIA = Decimal("0.01")  # a SEFAZ aceita ±0,01 nas validações de valor


class _Base:
    def __init__(self, inf, regime: Regime | str | None):
        self.inf = inf
        self.relatorio = Relatorio(inf.get("Id", "").removeprefix("NFe"))
        self.achados = self.relatorio.achados
        self.dets = inf.findall("det")
        emit, dest, ide = (inf.find(x) for x in ("emit", "dest", "ide"))
        self.uf_emit, self.uf_dest = _txt(emit, "enderEmit/UF"), _txt(dest, "enderDest/UF")
        self.data = date.fromisoformat(_txt(ide, "dhEmi")[:10])
        self.regime = self._regime(_txt(emit, "CRT"), regime)
        credito = next((c for d in self.dets if (c := _dec(_grupo(d, "imposto/ICMS"), "pCredSN"))), None)
        self.emitente = Participante(
            self.uf_emit,
            self.regime,
            industria=any(_no(d, "imposto/IPI/IPITrib") is not None for d in self.dets),
            aliquota_credito_sn=credito,
        )
        self.destinatario = Participante(self.uf_dest, contribuinte_icms=_txt(dest, "indIEDest") == "1")
        self.consumidor_final = _txt(ide, "indFinal") == "1"

    def anotar(self, tipo, campo, nota, esperado, item=None, detalhe=""):
        self.achados.append(Achado(tipo, campo, nota, esperado, item, detalhe))

    def comparar(self, n, campo, informado, esperado, detalhe="", tolerancia=TOLERANCIA):
        if informado is None and not esperado:
            return
        if informado is None:
            self.anotar("regra", campo, None, esperado, n, f"devido e ausente na nota: {detalhe}")
        elif abs(informado - (esperado or ZERO)) > tolerancia:
            self.anotar("regra", campo, informado, esperado or ZERO, n, detalhe)

    def _regime(self, crt, regime) -> Regime:
        if crt in ("1", "2", "4"):
            return Regime.SIMPLES
        if regime is not None:
            return Regime(regime)
        aliquotas = {_dec(_grupo(d, "imposto/PIS"), "pPIS") for d in self.dets}
        if Decimal("1.65") in aliquotas:
            return Regime.REAL
        if Decimal("0.65") in aliquotas:
            return Regime.PRESUMIDO
        self.anotar("aviso", "CRT", crt, None, detalhe="regime não deduzível pelo PIS: considerado Lucro Real")
        return Regime.REAL
