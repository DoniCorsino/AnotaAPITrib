"""Chama o cálculo na ordem certa: tributos legados primeiro, IBS/CBS depois, na calculadora do regime."""

from __future__ import annotations

import asyncio
import copy
from datetime import date
from decimal import Decimal

import httpx

from . import clientes, config
from . import ncm as consulta_ncm
from .municipio import validar_municipio
from .payloads import EntradaInvalida
from .regime import Regime, obter_regime
from .roteamento import Rota, rota_para

CALCULADOS = ("CALCULADO", "CALCULO_SIMULADO")
ANO_INICIO_IBS_CBS = 2026


class LegadoRecusou(Exception):
    def __init__(self, status: int, corpo):
        self.status, self.corpo = status, corpo


def _conferir_estrutura(nota: dict) -> None:
    """emitente e destinatario são objetos, e itens é uma lista de objetos: sem isso o resto do cálculo quebra em 500."""
    for campo in ("emitente", "destinatario"):
        if not isinstance(nota.get(campo), dict):
            raise EntradaInvalida(f"{campo} é obrigatório e deve ser um objeto", "SVC-117", f"#/{campo}")
    itens = nota.get("itens")
    if itens is not None and not isinstance(itens, list):
        raise EntradaInvalida("itens deve ser uma lista", "SVC-117", "#/itens")
    for n, item in enumerate(itens or []):
        if not isinstance(item, dict):
            raise EntradaInvalida("cada item deve ser um objeto", "SVC-117", f"#/itens/{n}")


def _normalizar(nota: dict) -> dict:
    _conferir_estrutura(nota)
    nota = copy.deepcopy(nota)
    nota.setdefault(
        "data", date.today().isoformat()
    )  # as duas pontas precisam da mesma data
    if not nota.get("itens"):
        raise EntradaInvalida(
            "a nota precisa de ao menos um item", "SVC-100", "#/itens"
        )
    if str((nota.get("destinatario") or {}).get("uf", "")).upper() == "EX":
        _classificar_exportacao(nota)
    return nota


def _classificar_exportacao(nota: dict) -> None:
    """Exportação de bem sem classificação informada: 410004 (Exportações de bens e serviços), com aviso."""
    assumidos = []
    for n, item in enumerate(nota["itens"], 1):
        ibs = item.setdefault("ibs_cbs", {})
        if not ibs.get("cclass_trib"):
            ibs.update({"cst": "410", "cclass_trib": "410004"})
            assumidos.append(n)
    nota["_cclass_assumido"] = assumidos


def _validar_municipio(nota: dict, regime: Regime) -> None:
    """O IBS é do destino; na exportação vale a UF do emitente. O Simples não usa o município."""
    if regime is Regime.SIMPLES or not nota.get("municipio"):
        return
    exportacao = str(nota["destinatario"].get("uf", "")).upper() == "EX"
    uf = nota["emitente" if exportacao else "destinatario"].get("uf", "")
    validar_municipio(nota["municipio"], uf)


def _estado_geral(ibs: list[dict]) -> str:
    """Resumo do IBS/CBS da nota inteira, para o cliente não precisar olhar item a item."""
    estados = [i.get("estado") for i in ibs]
    if all(e in CALCULADOS for e in estados):
        return "COMPLETO"
    if all(e == "NAO_APLICAVEL" for e in estados):
        return "NAO_APLICAVEL"
    return "PARCIAL" if any(e in CALCULADOS for e in estados) else "NAO_CALCULADO"


def _para_legado(nota: dict) -> dict:
    """O tributos-br não conhece os campos de IBS/CBS."""
    legado = copy.deepcopy(nota)
    legado.pop("municipio", None)
    legado.pop("_cclass_assumido", None)
    if (nota.get("compra_governamental") or {}).get("tp_oper_gov") == 4:
        legado["icms_previsto"] = True  # tpOperGov=4: a NT pede o ICMS previsto do fornecimento
    legado.pop("compra_governamental", None)
    legado["emitente"].pop("crt", None)
    legado["emitente"].pop("tp_regime_ibs_cbs", None)
    for item in legado["itens"]:
        item.pop("ibs_cbs", None)
    return legado


async def _legado(nota: dict) -> dict:
    resposta = await clientes.post(
        f"{config.TRIBUTOS_BR_URL}/calcular", _para_legado(nota)
    )
    if resposta.status_code != 200:
        raise LegadoRecusou(resposta.status_code, resposta.json())
    return resposta.json()


def _falha(n: int, estado: str, codigo: str, detalhe) -> list[dict]:
    return [
        {"estado": estado, "erros": [{"code": codigo, "detail": detalhe}]}
        for _ in range(n)
    ]


async def _ibs_cbs(nota: dict, legado: dict, rota: Rota) -> list[dict]:
    """Nunca levanta: se o IBS/CBS falhar, os tributos legados já calculados continuam valendo."""
    n = len(nota["itens"])
    if date.fromisoformat(nota["data"]).year < ANO_INICIO_IBS_CBS:
        return [
            {
                "estado": "NAO_APLICAVEL",
                "erros": [],
                "motivo": f"IBS e CBS só existem a partir de {ANO_INICIO_IBS_CBS}",
            }
            for _ in range(n)
        ]
    try:
        payload = rota.montar(nota, legado)
    except EntradaInvalida as erro:
        return [
            {
                "estado": "INCONSISTENCIA_ENTRADA",
                "erros": [
                    {"code": erro.codigo, "detail": str(erro), "pointer": erro.pointer}
                ],
            }
            for _ in range(n)
        ]
    try:
        resposta = await clientes.post(rota.url, payload)
    except httpx.HTTPError as erro:
        return _falha(
            n,
            "FALHA_TECNICA",
            "SVC-002",
            f"{rota.nome} indisponível: {type(erro).__name__}",
        )
    if resposta.status_code >= 500:
        return _falha(
            n,
            "FALHA_TECNICA",
            "SVC-003",
            f"{rota.nome} respondeu {resposta.status_code}",
        )
    corpo = resposta.json()
    if resposta.status_code != 200:  # operação inteira recusada pela Receita
        return [
            {
                "estado": "INCONSISTENCIA_ENTRADA",
                "erros": corpo.get("errors") or [corpo],
            }
            for _ in range(n)
        ]
    return rota.ler(corpo)


def _ncm_valido(ncm) -> bool:
    return isinstance(ncm, str) and len(ncm.replace(".", "").strip()) == 8 and ncm.replace(".", "").strip().isdigit()


async def _consultar_ncms(nota: dict) -> dict:
    """Consulta cada NCM distinto da nota. Falha de uma consulta não derruba o cálculo: vira só ausência de aviso."""
    unicos = sorted({i["ncm"].replace(".", "").strip() for i in nota["itens"] if _ncm_valido(i.get("ncm"))})
    if not unicos:
        return {}
    data = date.fromisoformat(nota["data"])
    resultados = await asyncio.gather(
        *(consulta_ncm.consultar(ncm, data) for ncm in unicos), return_exceptions=True
    )
    return {ncm: r for ncm, r in zip(unicos, resultados) if not isinstance(r, BaseException)}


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


def _codigos_sugeridos(info: dict | None) -> list[str]:
    """cClassTrib sugeridos pela consulta de NCM: a consulta devolve objetos {codigo, nome}."""
    brutos = (info or {}).get("cclass_trib_sugeridos") or []
    return [str(s["codigo"] if isinstance(s, dict) else s) for s in brutos]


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
    nota: dict, legado: dict, totais: dict, completo: bool, calculadora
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
    legado["valor_nota_inclui_ibs_cbs"] = soma
    if not soma:
        return
    for item in legado["itens"]:
        calculo = item["ibs_cbs"]
        extra = Decimal(str((calculo.get("cbs") or {}).get("valor") or 0))
        extra += Decimal(str((calculo.get("ibs") or {}).get("valor") or 0))
        extra += Decimal(str((calculo.get("imposto_seletivo") or {}).get("valor") or 0))
        if item.get("valor_total") is not None:
            item["valor_total"] = str(
                (Decimal(item["valor_total"]) + extra).quantize(Decimal("0.01"))
            )
    if legado.get("valor_nota") is not None:
        extra_nota = sum(totais[k] for k in ("CBS", "IBS", "IS") if k in totais)
        legado["valor_nota"] = str(
            (Decimal(legado["valor_nota"]) + extra_nota).quantize(Decimal("0.01"))
        )


def _dec(valor) -> Decimal:
    return Decimal(str(valor)) if valor not in (None, "") else Decimal(0)


def _montar_w03(legado: dict, ibs: list[dict], tem_is: bool) -> dict:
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


def _juntar(nota: dict, legado: dict, ibs: list[dict], calculadora: str | None, ncms: dict | None = None) -> dict:
    """Total de CBS/IBS só existe se todos os itens foram calculados; senão é null, nunca "0"."""
    totais = {"CBS": Decimal(0), "IBS": Decimal(0), "IS": Decimal(0)}
    tem_is = False
    completo = True
    for n, (item, calculo) in enumerate(zip(legado["itens"], ibs, strict=True), 1):
        item["numero"] = n
        item["ibs_cbs"] = calculo
        info_ncm = (ncms or {}).get(str(nota["itens"][n - 1].get("ncm", "")).replace(".", "").strip())
        _avisar_cclass(nota, n, item, _codigos_sugeridos(info_ncm))
        _avisar_ncm(nota, n, item, info_ncm)
        if calculo.get("estado") == "NAO_CALCULADO" and not calculo.get("erros"):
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
    legado.setdefault("totais", {}).update(
        {k: str(v) if completo else None for k, v in totais.items()}
    )
    # vBCIBSCBS: soma da base de IBS/CBS; null se algum item não foi calculado
    base_ibs = sum(
        (Decimal(str(c["base_calculo"])) for c in ibs if c.get("base_calculo") is not None),
        Decimal(0),
    )
    if any(c.get("base_calculo") is not None for c in ibs):
        legado.setdefault("bases", {})["IBS_CBS"] = str(base_ibs) if completo else None
    _somar_ibs_cbs_no_valor(nota, legado, totais, completo, calculadora)
    if completo and calculadora == "regime-regular":
        legado["w03"] = _montar_w03(legado, ibs, tem_is)
        if legado.get("valor_nota_inclui_ibs_cbs"):
            legado["w03"]["vNFTot"] = legado["valor_nota"]
    legado["calculadora_ibs_cbs"] = calculadora
    legado["estado_ibs_cbs"] = _estado_geral(ibs)
    return legado


async def calcular(nota: dict) -> dict:
    regime = obter_regime(nota)  # regime.py
    nota = _normalizar(nota)
    _validar_municipio(nota, regime)  # antes de chamar qualquer dependência
    legado, ncms = await asyncio.gather(_legado(nota), _consultar_ncms(nota))  # 1º: ICMS, DIFAL, ST, IPI, PIS/COFINS; NCM: avisos
    if regime is Regime.MEI:  # MEI (CRT 4) não informa IBS/CBS: a Receita recusa (VSN-019)
        n = len(nota["itens"])
        ibs = [
            {
                "estado": "NAO_APLICAVEL",
                "erros": [],
                "motivo": "MEI (CRT 4) não informa IBS/CBS (NT 2026.005)",
            }
            for _ in range(n)
        ]
        return _juntar(nota, legado, ibs, None, ncms)
    rota = rota_para(regime)  # roteamento.py: qual calculadora da Receita
    ibs = await _ibs_cbs(nota, legado, rota)  # 2º: IBS/CBS, com os valores do passo 1
    return _juntar(nota, legado, ibs, rota.nome, ncms)
