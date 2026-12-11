"""Monta o que cada calculadora da Receita recebe e lê o que ela devolve (regime regular e Simples).

Entrada de IBS/CBS no item da nota (bloco `ibs_cbs`):
  regime regular: cst, cclass_trib e, a partir de 2027, aliquotas_nominais {cbs, ibs_estadual, ibs_municipal} (opcional em 2027)
  Simples:        cclass_trib, c_ativ_sn, p_ibs_sn, p_cbs_sn
Imposto Seletivo, no item (ibs_cbs.imposto_seletivo): cst, cclass_trib, base_calculo, quantidade, unidade,
  imposto_informado; as alíquotas ficam em aliquotas_nominais.imposto_seletivo {ad_valorem, ad_rem}.
  No Simples, imposto_seletivo.valor é o IS já calculado.
Compra governamental, na nota: compra_governamental {tp_ente_gov 1 a 4, tp_oper_gov 1 a 5 (opcional)}

Camada: Tributo IBS/CBS. Responde: onde o JSON enviado à Receita é criado e o devolvido, lido.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from app.comum.erros import CODIGOS, EntradaInvalida

ZERO = Decimal(0)
_CENTAVOS = Decimal("0.01")
DATA_MINIMA_SIMPLES = "2027-01-01"  # início da vigência de NF-e na calculadora do Simples (TIPO_DFE_CALCULO_SIMPLES_NACIONAL)

# Alíquotas nominais que a lei já fixou, usadas quando o cliente não informa. A calculadora da Receita não as tem.
# 2027: IBS 0,05% estadual e 0,05% municipal (LC 214/2025, art. 344). CBS 10,4%: referência de 10,5%
# (Resolução do Senado 61/2026, DOU 11/12/2026) menos 0,1 ponto (LC 214/2025, art. 347).
# 2028 em diante fica de fora até o Senado fixar a referência de cada ano. Compra governamental também:
# a calculadora não aplica o redutor da Resolução 61/2026 (39,7%), então o padrão sairia a maior.
ALIQUOTAS_NOMINAIS_PADRAO = {2027: {"cbs": "10.4", "ibs_estadual": "0.05", "ibs_municipal": "0.05"}}

# grupos da Receita que viram campo próprio quando existem: (nome na Receita, onde fica, nome no item)
_EXTRAS_GRUPO = (
    ("gTribRegular", "tributacao_regular"),
    ("gTribCompraGov", "compra_governamental"),
)
_EXTRAS_IBSCBS = (
    ("gIBSCBSMono", "monofasico"),
    ("gCredPresOper", "credito_presumido"),
    ("gEstornoCred", "estorno_credito"),
    ("gAjusteCompet", "ajuste_competencia"),
    ("gTransfCred", "transferencia_credito"),
)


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


def _tributacao_regular(item: dict) -> dict | None:
    """CST/cClassTrib da tributação regular (CST 550, suspensão: a Receita exige o grupo tributacaoRegular).

    Vem de ibs_cbs.cst_reg e ibs_cbs.cclass_trib_reg; sem os dois o grupo não vai.
    """
    ibs = item.get("ibs_cbs") or {}
    cst, cclass = ibs.get("cst_reg"), ibs.get("cclass_trib_reg")
    if cst in (None, "") or cclass in (None, ""):
        return None
    return {"cst": str(cst), "cClassTrib": str(cclass)}


def _compra_governamental(nota: dict) -> tuple[int, int | None] | None:
    """(tpEnteGov, tpOperGov) da nota, ou None quando não é compra governamental."""
    bloco = nota.get("compra_governamental")
    if not bloco:
        return None

    def inteiro(campo, validos, obrigatorio):
        valor = bloco.get(campo)
        if valor in (None, "") and not obrigatorio:
            return None
        try:
            numero = int(valor)
        except (TypeError, ValueError):
            numero = None
        if numero not in validos:
            raise EntradaInvalida(
                f"compra_governamental.{campo} deve ser um de {sorted(validos)}",
                CODIGOS["compra_governamental"],
                f"#/compra_governamental/{campo}",
            )
        return numero

    return (
        inteiro("tp_ente_gov", {1, 2, 3, 4}, True),
        inteiro("tp_oper_gov", {1, 2, 3, 4, 5}, False),
    )


def _imposto_seletivo(item: dict, n: int, resultado: dict) -> dict | None:
    """Grupo impostoSeletivo da Receita.

    Sem base informada, vale o valor da operação sem ICMS, PIS e COFINS: a base do IS é o valor integral da
    operação menos os tributos do art. 12, § 2º, da LC 214/2025 (arts. 415 e 417, § 4º).
    """
    bloco = (item.get("ibs_cbs") or {}).get("imposto_seletivo")
    if not bloco:
        return None
    for campo, chave in (("cst", "imposto_seletivo.cst"), ("cclass_trib", "imposto_seletivo.cclass_trib")):
        if bloco.get(campo) in (None, ""):
            raise EntradaInvalida(
                f"ibs_cbs.imposto_seletivo.{campo} é obrigatório no item {n}",
                CODIGOS[chave],
                f"#/itens/{n - 1}/ibs_cbs/imposto_seletivo/{campo}",
            )
    base = bloco.get("base_calculo")
    if base in (None, ""):
        tributos = resultado.get("tributos") or {}
        descontos = sum((_dec(tributos[nome]["valor"]) for nome in ("ICMS", "PIS", "COFINS") if nome in tributos), ZERO)
        base = max(_dec(resultado["valor_operacao"]) - descontos, ZERO)
    saida = {
        "cst": str(bloco["cst"]),
        "cClassTrib": str(bloco["cclass_trib"]),
        "baseCalculo": _dec(base),
    }
    for campo, destino in (("quantidade", "quantidade"), ("unidade", "unidade"), ("imposto_informado", "impostoInformado")):
        if bloco.get(campo) not in (None, ""):
            saida[destino] = bloco[campo] if campo == "unidade" else _dec(bloco[campo])
    return saida


def _exportacao(nota: dict) -> bool:
    return str(nota["destinatario"].get("uf", "")).upper() == "EX"


def _ano(nota: dict) -> int:
    return date.fromisoformat(nota["data"]).year


# ---------- regime regular ----------


def montar_regular(nota: dict, locais: dict) -> dict:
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
        zip(nota["itens"], locais["itens"], strict=True), 1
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
            "vICMSMono": valor("ICMS_MONO"),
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
        if trib_regular := _tributacao_regular(item):
            saida["tributacaoRegular"] = trib_regular
        if imposto_sel := _imposto_seletivo(item, n, resultado):
            # com IS, a Receita deriva a base de IBS/CBS: base do IS + IS (não aceita junto dos componentes)
            saida["impostoSeletivo"] = imposto_sel
            del saida["gComponentesBC"]
        if ano >= 2027:  # antes disso a Receita proíbe o campo
            informadas = (item.get("ibs_cbs") or {}).get("aliquotas_nominais") or {}
            # o que o cliente informar vale no lugar do padrão
            padrao = {} if nota.get("compra_governamental") else ALIQUOTAS_NOMINAIS_PADRAO.get(ano, {})
            nominais = padrao | {
                c: v for c, v in informadas.items() if v not in (None, "")
            }
            faltam = [
                c
                for c in ("cbs", "ibs_estadual", "ibs_municipal")
                if nominais.get(c) in (None, "")
            ]
            if faltam:
                raise EntradaInvalida(
                    f"ibs_cbs.aliquotas_nominais.{faltam[0]} é obrigatório no item {n} "
                    f"em {ano}: a API não tem alíquota padrão para essa operação",
                    CODIGOS["aliquotas_nominais"],
                    f"#/itens/{n - 1}/ibs_cbs/aliquotas_nominais/{faltam[0]}",
                )
            saida["aliquotasNominais"] = {
                "cbs": _dec(nominais["cbs"]),
                "ibsEstadual": _dec(nominais["ibs_estadual"]),
                "ibsMunicipal": _dec(nominais["ibs_municipal"]),
            }
            if is_nominal := nominais.get("imposto_seletivo"):
                saida["aliquotasNominais"]["impostoSeletivo"] = {
                    destino: _dec(is_nominal[campo])
                    for campo, destino in (("ad_valorem", "adValorem"), ("ad_rem", "adRem"))
                    if is_nominal.get(campo) not in (None, "")
                }
        itens.append(saida)
    operacao = {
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
    if governo := _compra_governamental(nota):
        ente, oper = governo
        operacao["gCompraGov"] = {"tpEnteGov": ente} | (
            {"tpOperGov": oper} if oper else {}
        )
    return operacao


def _extras_regular(ibscbs: dict, grupo: dict) -> dict:
    extras = {
        novo: grupo[velho] for velho, novo in _EXTRAS_GRUPO if grupo.get(velho)
    }
    extras |= {novo: ibscbs[velho] for velho, novo in _EXTRAS_IBSCBS if ibscbs.get(velho)}
    return extras


def _diferimento(componente: dict) -> dict:
    """gDif da Receita (pDif e vDif): só aparece quando há diferimento."""
    dif = componente.get("gDif")
    return {"diferimento": {"percentual": dif.get("pDif"), "valor": dif.get("vDif")}} if dif else {}


def _motivo_estado(obj: dict) -> dict:
    """Item que a Receita não calculou: `motivoEstado` (código e descrição) vira `motivo`."""
    motivo = obj.get("motivoEstado") or {}
    if not (motivo.get("codigo") or motivo.get("descricao")):
        return {}
    return {"motivo": f"{motivo.get('codigo')}: {motivo.get('descricao')}"}


def ler_regular(resposta: dict) -> list[dict]:
    saida = []
    for obj in resposta.get("objetos", []):
        ibscbs = (obj.get("tribCalc") or {}).get("IBSCBS") or {}
        grupo = ibscbs.get("gIBSCBS") or {}
        item = {
            "estado": obj.get("estadoItem"),
            "erros": obj.get("erros", []),
            "oficial": obj.get("tribCalc"),
        } | _motivo_estado(obj)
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
                }
                | _diferimento(cbs),
                "ibs_uf": {
                    "aliquota": (uf.get("gRed") or {}).get(
                        "pAliqEfet", uf.get("pIBSUF")
                    ),
                    "valor": uf.get("vIBSUF"),
                }
                | _diferimento(uf),
                "ibs_mun": {
                    "aliquota": (mun.get("gRed") or {}).get(
                        "pAliqEfet", mun.get("pIBSMun")
                    ),
                    "valor": mun.get("vIBSMun"),
                }
                | _diferimento(mun),
                "ibs": {"valor": grupo.get("vIBS")},
            }
        item |= _extras_regular(ibscbs, grupo)
        if imposto := (obj.get("tribCalc") or {}).get("IS"):
            item["imposto_seletivo"] = {
                "base_calculo": imposto.get("vBCIS"),
                "aliquota_ad_valorem": imposto.get("pIS"),
                "aliquota_ad_rem": imposto.get("adRemIS"),
                "valor": imposto.get("vIS"),
            }
        saida.append(item)
    return saida


# ---------- Simples Nacional ----------


def montar_simples(nota: dict, locais: dict) -> dict:
    """Base do Simples: o valor da operação que o tributos-br devolve. ICMS, PIS e COFINS não se subtraem."""
    itens = []
    for n, (item, resultado) in enumerate(
        zip(nota["itens"], locais["itens"], strict=True), 1
    ):
        base = _dec(resultado["valor_operacao"])
        itens.append(
            {
                "numero": n,
                "cAtivSN": str(_bloco(item, "c_ativ_sn", n)),
                "cClassTrib": _bloco(item, "cclass_trib", n),
                "ncm": item["ncm"],
                "baseCalculo": str(base.quantize(_CENTAVOS)),
                "valorImpostoSeletivo": str(
                    _dec(((item.get("ibs_cbs") or {}).get("imposto_seletivo") or {}).get("valor")).quantize(_CENTAVOS)
                ),
                "pIBSSN": str(_bloco(item, "p_ibs_sn", n)),
                "pCBSSN": str(_bloco(item, "p_cbs_sn", n)),
            }
        )
    operacao = {
        "id": uuid.uuid4().hex,
        "versao": "2.0.0",
        # a calculadora do Simples só tem vigência de NF-e a partir de 2027 (VSN-015); nota anterior é calculada nessa data
        "data": max(nota["data"], DATA_MINIMA_SIMPLES),
        "tpDoc": "55",
        "CRT": str(nota["emitente"].get("crt", "1")),
        "itens": itens,
    }
    if governo := _compra_governamental(nota):
        operacao["tpEnteGov"] = str(governo[0])
    # CRT 3 que optou pelo Simples: a Receita só calcula com tpRegimeIBSCBS=2 (NT 2026.005, C21a)
    tp_regime = nota["emitente"].get("tp_regime_ibs_cbs")
    if tp_regime not in (None, ""):
        operacao["tpRegimeIBSCBS"] = str(tp_regime)
    return operacao


def ler_simples(resposta: dict) -> list[dict]:
    saida = []
    for obj in resposta.get("objetos", []):
        t = obj.get("tribCalc") or {}
        item = {
            "estado": obj.get("estadoItem"),
            "erros": obj.get("erros", []),
            "oficial": t,
        } | _motivo_estado(obj)
        if "vBC" in t:
            item |= {
                "base_calculo": t.get("vBC"),
                "cbs": {"aliquota": t.get("pCBSSN"), "valor": t.get("vCBSSN")},
                "ibs": {"aliquota": t.get("pIBSSN"), "valor": t.get("vIBSSN")},
                # CRT 3 que optou pelo Simples: o imposto existe, mas fica pendente/suspenso e o devido é 0.00
                "pendente_suspenso": {
                    "cbs": t.get("vCBSPendSusp"),
                    "ibs": t.get("vIBSPendSusp"),
                },
            }
            if (t.get("IS") or {}).get("valor") not in (None, "", "0.00", "0"):
                item["imposto_seletivo"] = {"valor": t["IS"]["valor"]}
        saida.append(item)
    return saida
