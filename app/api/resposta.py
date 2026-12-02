"""Junta os tributos locais com o IBS/CBS da Receita: avisos, totais, valor da nota e grupo W03.

Camada: API (JSON de saída). Responde: onde o JSON de resposta é montado.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

CALCULADOS = ("CALCULADO", "CALCULO_SIMULADO")


def estado_geral(ibs: list[dict]) -> str:
    """Resumo do IBS/CBS da nota inteira, para o cliente não precisar olhar item a item."""
    estados = [i.get("estado") for i in ibs]
    if all(e in CALCULADOS for e in estados):
        return "COMPLETO"
    if all(e == "NAO_APLICAVEL" for e in estados):
        return "NAO_APLICAVEL"
    return "PARCIAL" if any(e in CALCULADOS for e in estados) else "NAO_CALCULADO"


def _codigos_sugeridos(info: dict | None) -> list[str]:
    """cClassTrib sugeridos pela consulta de NCM: a consulta devolve objetos {codigo, nome}."""
    brutos = (info or {}).get("cclass_trib_sugeridos") or []
    return [str(s["codigo"] if isinstance(s, dict) else s) for s in brutos]


def _avisar_ncm(nota: dict, n: int, item: dict, info: dict | None) -> None:
    """NCM fora da tabela vigente do Siscomex, ou sujeito ao Imposto Seletivo sem IS informado no item."""
    if not info:
        return
    bruto = nota["itens"][n - 1]
    if info.get("existe") is False:
        item.setdefault("avisos", []).append(
            {"tributo": "NCM", "aviso": f"NCM {info['ncm']} não consta na tabela vigente do Siscomex ({info['data']})"}
        )
    sujeito = (info.get("imposto_seletivo") or {}).get("sujeito")
    if sujeito and not (bruto.get("ibs_cbs") or {}).get("imposto_seletivo"):
        item.setdefault("avisos", []).append(
            {"tributo": "IBS_CBS", "aviso": f"NCM {info['ncm']} é sujeito ao Imposto Seletivo: informe imposto_seletivo no item"}
        )


def _avisar_cclass(nota: dict, n: int, item: dict, sugeridos: list[str]) -> None:
    """NCM listado em anexo da LC 214 (cesta básica, regimes especiais) com cClassTrib que não o contempla."""
    bruto = nota["itens"][n - 1]
    informado = (bruto.get("ibs_cbs") or {}).get("cclass_trib")
    if sugeridos and informado and informado not in sugeridos:
        item.setdefault("avisos", []).append(
            {
                "tributo": "IBS_CBS",
                "aviso": (
                    f"NCM {bruto['ncm']} consta nos anexos da LC 214/2025 "
                    f"(cClassTrib {', '.join(sugeridos)}), mas foi informado {informado}: confira a classificação"
                ),
            }
        )


def _somar_ibs_cbs_no_valor(
    nota: dict, locais: dict, totais: dict, completo: bool, calculadora
) -> None:
    """A partir de 2027 o vItem soma vIBS, vCBS e vIS e o vNFTot soma os vItem (NT 2025.002 v1.53, VB01-10 e W60-10).

    Em 2025 e 2026 a NT manda não somar. No Simples o IBS/CBS fica em gTribSN, que a regra não soma.
    """
    soma = (
        bool(nota.get("data"))
        and date.fromisoformat(nota["data"]).year >= 2027
        and completo
        and calculadora == "regime-regular"
    )
    locais["valor_nota_inclui_ibs_cbs"] = soma
    if not soma:
        return
    for item in locais["itens"]:
        calculo = item["ibs_cbs"]
        extra = Decimal(str((calculo.get("cbs") or {}).get("valor") or 0))
        extra += Decimal(str((calculo.get("ibs") or {}).get("valor") or 0))
        extra += Decimal(str((calculo.get("imposto_seletivo") or {}).get("valor") or 0))
        if item.get("valor_total") is not None:
            item["valor_total"] = str(
                (Decimal(item["valor_total"]) + extra).quantize(Decimal("0.01"))
            )
    if locais.get("valor_nota") is not None:
        extra_nota = sum(totais[k] for k in ("CBS", "IBS", "IS") if k in totais)
        locais["valor_nota"] = str(
            (Decimal(locais["valor_nota"]) + extra_nota).quantize(Decimal("0.01"))
        )


def _dec(valor) -> Decimal:
    return Decimal(str(valor)) if valor not in (None, "") else Decimal(0)


def _montar_w03(locais: dict, ibs: list[dict], tem_is: bool) -> dict:
    """Grupo W03 da NF-e (IBSCBSTot e ISTot), com as tags do XML: cada total é a soma do campo dos itens."""

    def soma(extrair) -> Decimal:
        return sum((_dec(extrair(c)) for c in ibs), Decimal(0))

    def dev(c, grupo):
        g = (((c.get("oficial") or {}).get("IBSCBS") or {}).get("gIBSCBS") or {}).get(grupo) or {}
        return (g.get("gDevTrib") or {}).get("vDevTrib")

    def dif(c, chave):
        return ((c.get(chave) or {}).get("diferimento") or {}).get("valor")

    def din(valor: Decimal) -> str:
        return str(valor.quantize(Decimal("0.01")))

    w03 = {
        "IBSCBSTot": {
            "vBCIBSCBS": din(soma(lambda c: c.get("base_calculo"))),
            "gIBS": {
                "gIBSUF": {
                    "vDif": din(soma(lambda c: dif(c, "ibs_uf"))),
                    "vDevTrib": din(soma(lambda c: dev(c, "gIBSUF"))),
                    "vIBSUF": din(soma(lambda c: (c.get("ibs_uf") or {}).get("valor"))),
                },
                "gIBSMun": {
                    "vDif": din(soma(lambda c: dif(c, "ibs_mun"))),
                    "vDevTrib": din(soma(lambda c: dev(c, "gIBSMun"))),
                    "vIBSMun": din(soma(lambda c: (c.get("ibs_mun") or {}).get("valor"))),
                },
                "vIBS": din(soma(lambda c: (c.get("ibs") or {}).get("valor"))),
                "vCredPres": "0.00",
                "vCredPresCondSus": "0.00",
            },
            "gCBS": {
                "vDif": din(soma(lambda c: dif(c, "cbs"))),
                "vDevTrib": din(soma(lambda c: dev(c, "gCBS"))),
                "vCBS": din(soma(lambda c: (c.get("cbs") or {}).get("valor"))),
                "vCredPres": "0.00",
                "vCredPresCondSus": "0.00",
            },
        }
    }
    if tem_is:
        w03["ISTot"] = {"vIS": din(soma(lambda c: (c.get("imposto_seletivo") or {}).get("valor")))}
    return w03


def juntar(nota: dict, locais: dict, ibs: list[dict], calculadora: str | None, ncms: dict | None = None) -> dict:
    """Total de CBS/IBS só existe se todos os itens foram calculados; senão é null, nunca "0"."""
    totais = {"CBS": Decimal(0), "IBS": Decimal(0), "IS": Decimal(0)}
    tem_is = False
    completo = True
    for n, (item, calculo) in enumerate(zip(locais["itens"], ibs, strict=True), 1):
        item["numero"] = n
        item["ibs_cbs"] = calculo
        info_ncm = (ncms or {}).get(str(nota["itens"][n - 1].get("ncm", "")).replace(".", "").strip())
        _avisar_cclass(nota, n, item, _codigos_sugeridos(info_ncm))
        _avisar_ncm(nota, n, item, info_ncm)
        if calculo.get("estado") == "NAO_CALCULADO" and not calculo.get("erros") and not calculo.get("motivo"):
            item.setdefault("avisos", []).append(
                {
                    "tributo": "IBS_CBS",
                    "aviso": "a Receita não calculou o IBS/CBS deste item e não informou motivo: confira a calculadora do regime",
                }
            )
        if n in nota.get("_cclass_assumido", []):
            item.setdefault("avisos", []).append(
                {
                    "tributo": "IBS_CBS",
                    "aviso": "exportação sem classificação informada: assumido cClassTrib 410004 (CST 410)",
                }
            )
        if (nota["itens"][n - 1].get("ibs_cbs") or {}).get("imposto_seletivo"):
            item.setdefault("avisos", []).append(
                {
                    "tributo": "IBS_CBS",
                    "aviso": "com Imposto Seletivo a base de IBS/CBS é a base do IS mais o IS; sem base_calculo informada, a base do IS é o valor da operação sem ICMS, PIS e COFINS (LC 214/2025, arts. 415 e 417)",
                }
            )
        if calculo.get("estado") in CALCULADOS:
            valor_is = (calculo.get("imposto_seletivo") or {}).get("valor")
            if valor_is is not None:
                tem_is = True
                totais["IS"] += Decimal(str(valor_is))
            totais["CBS"] += Decimal(str((calculo.get("cbs") or {}).get("valor") or 0))
            totais["IBS"] += Decimal(str((calculo.get("ibs") or {}).get("valor") or 0))
        else:
            completo = False
    if not tem_is:
        del totais["IS"]  # só aparece quando algum item tem Imposto Seletivo
    locais.setdefault("totais", {}).update(
        {k: str(v) if completo else None for k, v in totais.items()}
    )
    # vBCIBSCBS: soma da base de IBS/CBS; null se algum item não foi calculado
    base_ibs = sum(
        (Decimal(str(c["base_calculo"])) for c in ibs if c.get("base_calculo") is not None),
        Decimal(0),
    )
    if any(c.get("base_calculo") is not None for c in ibs):
        locais.setdefault("bases", {})["IBS_CBS"] = str(base_ibs) if completo else None
    _somar_ibs_cbs_no_valor(nota, locais, totais, completo, calculadora)
    if completo and calculadora == "regime-regular":
        locais["w03"] = _montar_w03(locais, ibs, tem_is)
        if locais.get("valor_nota_inclui_ibs_cbs"):
            locais["w03"]["vNFTot"] = locais["valor_nota"]
    locais["calculadora_ibs_cbs"] = calculadora
    locais["estado_ibs_cbs"] = estado_geral(ibs)
    return locais
