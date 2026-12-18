"""A partir de 2027 o IBS, a CBS e o IS entram na base do ICMS, nas UFs ligadas em tributos/icms/dados/base_ibs_cbs.csv.

O IBS/CBS sai de uma base sem o ICMS, e o ICMS passa a incluir o IBS/CBS: um depende do outro. A primeira estimativa é
`devolvido ÷ (1 + e × t)`, com `e` = quanto o ICMS deduzido sobe por real acrescido e `t` = alíquota efetiva. As chamadas
seguintes à Receita conferem o valor e o corrigem até fechar.

Camada: Cálculo. Responde: como o IBS/CBS entra na base do ICMS.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.api.resposta import CALCULADOS
from app.calculo import tributos_locais
from app.comum.dominio import ZERO, centavos
from app.tributos.ibs_cbs import receita
from app.tributos.ibs_cbs.roteamento import Rota
from app.tributos.icms import tabelas as tabelas_icms

# chamadas à Receita depois da primeira, que o cálculo sem a regra já faz
_CONFERENCIAS = 3
_TOLERANCIA = Decimal("0.01")
# tributo da resposta -> (coluna da tabela, de quem é a UF)
_TRIBUTOS = {
    "ICMS": ("icms_proprio", "emitente"),
    "FCP": ("icms_proprio", "emitente"),
    "ICMS_ST": ("icms_st", "destinatario"),
    "FCP_ST": ("icms_st", "destinatario"),
    "DIFAL": ("difal", "destinatario"),
    "FCP_DIFAL": ("difal", "destinatario"),
}
# o que a Receita deduz da base do IBS/CBS e varia com o acréscimo (ICMS-ST não é deduzido)
_DEDUZIDOS = ("ICMS", "FCP", "DIFAL", "FCP_DIFAL")
_AVISO_UF = "IBS/CBS fora da base do {tributos}: a regra não está ligada para {uf}"
_AVISO_INCOMPLETO = (
    "ICMS incompleto: sem o IBS/CBS da Receita não dá para incluí-lo na base. Não emita a nota com estes valores"
)


def _numero(valor) -> Decimal:
    return Decimal(str(valor)) if valor not in (None, "") else ZERO


def _devolvido(calculo: dict) -> Decimal:
    """CBS + IBS + IS do item: o que entra na base do ICMS."""
    return sum((_numero((calculo.get(nome) or {}).get("valor")) for nome in ("cbs", "ibs", "imposto_seletivo")), ZERO)


def _deduzido(item: dict) -> Decimal:
    tributos = item["tributos"]
    return sum((_numero(tributos[nome]["valor"]) for nome in _DEDUZIDOS if nome in tributos), ZERO)


def _vale(nota: dict, rota: Rota) -> bool:
    return (
        rota.nome == "regime-regular"
        and date.fromisoformat(nota["data"]).year >= 2027
        and nota["emitente"].get("icms_inclui_ibs_cbs", True)
        and nota.get("finalidade") not in ("credito", "debito")
        and str(nota["destinatario"].get("uf", "")).upper() != "EX"
    )


def _elegiveis(nota: dict, locais: dict) -> tuple[list[int], dict[int, str]]:
    """Itens cuja base muda, e os avisos dos que têm tributo de UF desligada."""
    data = date.fromisoformat(nota["data"])
    elegiveis, avisos = [], {}
    for n, item in enumerate(locais["itens"]):
        desligados: dict[str, list[str]] = {}
        ligado = False
        for nome, tributo in item["tributos"].items():
            if nome not in _TRIBUTOS or not _numero(tributo.get("base")):
                continue
            coluna, ponta = _TRIBUTOS[nome]
            uf = str(nota[ponta]["uf"]).upper()
            if tabelas_icms.inclui_ibs_cbs(uf, coluna, data):
                ligado = True
            else:
                desligados.setdefault(uf, []).append(nome)
        if ligado:
            elegiveis.append(n)
        if desligados:
            avisos[n] = "; ".join(_AVISO_UF.format(tributos=", ".join(nomes), uf=uf) for uf, nomes in desligados.items())
    return elegiveis, avisos


def _avisar(locais: dict, n: int, aviso: str) -> None:
    locais["itens"][n].setdefault("avisos", []).append({"tributo": "ICMS", "aviso": aviso})


async def _estimar(nota: dict, locais: dict, ibs: list[dict], itens: list[int]) -> list[Decimal]:
    acrescimos = [ZERO] * len(ibs)
    for n in itens:
        acrescimos[n] = _devolvido(ibs[n])
    cheios = await tributos_locais.calcular_locais(nota, acrescimos)
    for n in itens:
        valor = acrescimos[n]
        liquida = _numero(ibs[n].get("base_calculo")) - _numero((ibs[n].get("imposto_seletivo") or {}).get("valor"))
        if valor and liquida > 0:
            peso = (_deduzido(cheios["itens"][n]) - _deduzido(locais["itens"][n])) / valor
            acrescimos[n] = centavos(valor / (1 + peso * valor / liquida))
    return acrescimos


async def _fechar(nota: dict, locais: dict, ibs: list[dict], rota: Rota, itens: list[int]) -> tuple[dict, list[dict]] | None:
    """Recalcula até o IBS/CBS da Receita ser o que está na base do ICMS; None quando não dá."""
    acrescimos = await _estimar(nota, locais, ibs, itens)
    for _ in range(_CONFERENCIAS):
        novos = await tributos_locais.calcular_locais(nota, acrescimos)
        conferido = await receita.calcular_ibs_cbs(nota, novos, rota)
        if any(conferido[n].get("estado") not in CALCULADOS for n in itens):
            return None
        devolvidos = [_devolvido(conferido[n]) if n in itens else ZERO for n in range(len(ibs))]
        diferenca = max(abs(a - b) for a, b in zip(acrescimos, devolvidos, strict=True))
        if not diferenca:
            break
        acrescimos = devolvidos
    # o arredondamento pode alternar 1 centavo sem nunca empatar: essa diferença é aceita
    return (novos, conferido) if diferenca <= _TOLERANCIA else None


async def aplicar(nota: dict, locais: dict, ibs: list[dict], rota: Rota) -> tuple[dict, list[dict]]:
    """Devolve os tributos locais e o IBS/CBS com a regra aplicada, ou os recebidos quando ela não vale."""
    if not _vale(nota, rota):
        return locais, ibs
    elegiveis, avisos = _elegiveis(nota, locais)
    calculados = [n for n in elegiveis if ibs[n].get("estado") in CALCULADOS]
    fechado = await _fechar(nota, locais, ibs, rota, calculados) if calculados else None
    if fechado:
        locais, ibs = fechado
    incompletos = [n for n in elegiveis if not fechado or n not in calculados]
    for n, aviso in avisos.items():
        _avisar(locais, n, aviso)
    for n in incompletos:
        _avisar(locais, n, _AVISO_INCOMPLETO)
    if elegiveis:
        locais["estado_icms_ibs_cbs"] = "INCOMPLETO" if incompletos else "COMPLETO"
    return locais, ibs
