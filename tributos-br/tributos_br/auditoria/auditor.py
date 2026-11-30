"""Orquestra a auditoria: lê o XML, confere as contas, recalcula e compara."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from ..calculo import calcular
from ..modelos import ZERO, Nota, Regime
from .base import _Base
from .contas import Contas
from .ibscbs import IbsCbs
from .itens import Itens
from .leitor import _dec, _txt
from .regras import Regras
from .relatorio import Relatorio


class _Auditoria(_Base, Contas, IbsCbs, Itens, Regras):
    def rodar(self) -> Relatorio:
        for det in self.dets:
            self.contas(int(det.get("nItem")), det)
            self.ibscbs(int(det.get("nItem")), det)
        self.totais_ibscbs()
        self.vitem_e_vnftot()
        ide = self.inf.find("ide")
        if _txt(ide, "tpNF") == "0" or _txt(ide, "finNFe") in ("2", "3", "4"):
            self.anotar(
                "aviso",
                "finNFe",
                _txt(ide, "finNFe"),
                "1",
                detalhe="entrada, complementar, ajuste ou devolução: só a conta foi conferida",
            )
            return self.relatorio
        itens = [self.item(det) for det in self.dets]
        nota = Nota(self.emitente, self.destinatario, itens, data=self.data, consumidor_final=self.consumidor_final)
        self.relatorio.recalculo = calcular(nota)
        for det, resultado in zip(self.dets, self.relatorio.recalculo.itens, strict=True):
            self.regras(int(det.get("nItem")), det, resultado.item, resultado.tributos)

        # a ST vem da nota (MVA não é inferida), então entra no total como informada
        st = sum((_dec(d, f"imposto/ICMS/*/{c}") or ZERO for d in self.dets for c in ("vICMSST", "vFCPST")), ZERO)
        total = _dec(self.inf, "total/ICMSTot/vNF")
        self.comparar(
            None,
            "vNF",
            total,
            self.relatorio.recalculo.valor_nota + st,
            "produtos − desconto + frete + seguro + outras + IPI + ST",
        )
        return self.relatorio


def auditar(xml: str | bytes | Path, *, regime: Regime | str | None = None) -> Relatorio:
    """`xml`: conteúdo ou caminho. `regime` só vale quando o CRT é 3 e o PIS da nota não o denuncia."""
    if isinstance(xml, Path) or (isinstance(xml, str) and not xml.lstrip().startswith("<")):
        xml = Path(xml).read_bytes()
    raiz = ET.fromstring(xml)
    # ERP exporta com e sem nfeProc, com e sem o namespace do portal
    for no in raiz.iter():
        no.tag = no.tag.rsplit("}", 1)[-1]
    inf = raiz if raiz.tag == "infNFe" else raiz.find(".//infNFe")
    if inf is None:
        raise ValueError("XML sem infNFe: não é uma NF-e")
    return _Auditoria(inf, regime).rodar()
