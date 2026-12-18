"""Tipos da nota e dos resultados (Nota, Item, Tributo...). Dinheiro e percentual em Decimal; 18 é 18%.

Camada: Comum. Responde: onde ficam os tipos e as constantes da nota e dos resultados.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum

from app.comum.erros import EntradaInvalida

ZERO = Decimal(0)
CEM = Decimal(100)


UFS = frozenset(
    [
        "AC",
        "AL",
        "AM",
        "AP",
        "BA",
        "CE",
        "DF",
        "ES",
        "GO",
        "MA",
        "MG",
        "MS",
        "MT",
        "PA",
        "PB",
        "PE",
        "PI",
        "PR",
        "RJ",
        "RN",
        "RO",
        "RR",
        "RS",
        "SC",
        "SE",
        "SP",
        "TO",
    ]
)


class Regime(str, Enum):
    SIMPLES = "simples"
    MEI = "mei"
    PRESUMIDO = "presumido"
    REAL = "real"

    @property
    def no_das(self) -> bool:
        """Simples e MEI recolhem ICMS, IPI, PIS e COFINS no DAS, sem destaque (LC 123/2006, art. 13)."""
        return self in (Regime.SIMPLES, Regime.MEI)


# finNFe da NF-e
FINALIDADES = frozenset(["normal", "complementar", "ajuste", "devolucao", "credito", "debito"])
_AVISO_FINALIDADE = {
    "devolucao": "devolução (finNFe=4): os valores devem repetir os da nota de origem; informe os mesmos itens, CST e "
    "alíquotas e confira o resultado contra a nota referenciada",
    "complementar": "nota complementar (finNFe=2): calculada como nota normal; confira se a base é só a diferença a complementar",
    "ajuste": "nota de ajuste (finNFe=3): calculada como nota normal; confira o valor ajustado",
    "credito": "nota de crédito (finNFe=5): leva só IBS/CBS, sem ICMS, IPI, PIS e COFINS (NT 2025.002)",
    "debito": "nota de débito (finNFe=6): leva só IBS/CBS, sem ICMS, IPI, PIS e COFINS (NT 2025.002)",
}


class Tratamento(str, Enum):
    REDUCAO_BASE = "reducao_base"
    ISENCAO = "isencao"
    NAO_TRIBUTADA = "nao_tributada"
    DIFERIMENTO = "diferimento"


@dataclass(frozen=True)
class Participante:
    uf: str
    regime: Regime = Regime.REAL
    contribuinte_icms: bool = True
    # destaca IPI
    industria: bool = False
    # CSOSN 101/201: alíquota de ICMS do DAS no mês
    aliquota_credito_sn: Decimal | None = None
    cnpj: str | None = None
    # destinatário na Zona Franca de Manaus, com inscrição na SUFRAMA: ICMS isento e PIS/COFINS a zero
    zfm: bool = False

    def __post_init__(self):
        object.__setattr__(self, "uf", self.uf.upper())
        if self.uf not in UFS:
            raise ValueError(f"UF inválida: {self.uf!r}")
        if self.zfm and self.uf != "AM":
            raise ValueError("zfm só vale para destinatário no Amazonas (AM)")
        object.__setattr__(self, "regime", Regime(self.regime))
        if self.aliquota_credito_sn is not None:
            object.__setattr__(self, "aliquota_credito_sn", D(self.aliquota_credito_sn))


@dataclass(frozen=True)
class Beneficio:
    """Benefício que a base de regras não tem."""

    tratamento: Tratamento
    percentual: Decimal = ZERO  # redução de base ou % diferido
    cbenef: str | None = None
    fundamento: str = "informado pelo usuário"
    # redução que o destino aplica no DIFAL/ST
    reducao_destino: Decimal = ZERO

    def __post_init__(self):
        object.__setattr__(self, "tratamento", Tratamento(self.tratamento))
        for nome in ("percentual", "reducao_destino"):
            valor = D(getattr(self, nome))
            if not 0 <= valor <= 100:
                raise ValueError(f"{nome} deve estar entre 0 e 100")
            object.__setattr__(self, nome, valor)


@dataclass(frozen=True)
class Item:
    ncm: str
    valor: Decimal  # vProd
    origem: int = 0  # 0 a 8, tabela da NF-e
    frete: Decimal = ZERO
    seguro: Decimal = ZERO
    outras: Decimal = ZERO
    desconto: Decimal = ZERO  # incondicional
    cest: str | None = None
    ex_tipi: str = ""
    descricao: str = ""
    # sobrescrevem as tabelas
    aliquota_ipi: Decimal | None = None
    aliquota_icms: Decimal | None = None
    mva: Decimal | None = None  # liga a ST
    mva_ajustada: bool = False  # a `mva` já é a aplicada (pMVAST do XML): não ajusta de novo
    # ST cobrada anteriormente: CST 60 (regime normal) ou CSOSN 500 (Simples e MEI); a nota não destaca ICMS próprio nem ST,
    # então não há o que deduzir das bases
    st_anterior: bool = False
    # código da base (conv52_91_anexo_i...) ou Beneficio
    beneficio: Beneficio | str | None = None
    # monofasico (CST 04) | aliquota_zero (06) | isenta (07) | suspensao (09)
    pis_cofins: str | None = None
    # informativa: volta na resposta e não multiplica `valor`
    quantidade: Decimal | None = None
    # CBS + IBS + IS do item, somados à base do ICMS a partir de 2027 (calculo/icms_com_ibs_cbs.py)
    ibs_cbs_na_base: Decimal = ZERO

    def __post_init__(self):
        if self.pis_cofins not in (None, "monofasico", "aliquota_zero", "isenta", "suspensao"):
            raise ValueError(f"pis_cofins inválido: {self.pis_cofins!r}")
        ncm = self.ncm.replace(".", "").strip()
        if len(ncm) != 8 or not ncm.isdigit():
            raise ValueError(f"NCM deve ter 8 dígitos: {self.ncm!r}")
        object.__setattr__(self, "ncm", ncm)
        if self.origem not in range(9):
            raise ValueError(f"origem deve ser de 0 a 8: {self.origem!r}")
        for nome in ("valor", "frete", "seguro", "outras", "desconto", "aliquota_ipi", "aliquota_icms", "mva", "quantidade", "ibs_cbs_na_base"):
            if (v := getattr(self, nome)) is not None:
                v = D(v)
                if v < 0:
                    raise EntradaInvalida(f"{nome} não pode ser negativo", "ENT-006", f"#/itens/{nome}")
                object.__setattr__(self, nome, v)
        if self.quantidade is not None and self.quantidade == 0:
            raise EntradaInvalida("quantidade deve ser maior que zero", "ENT-006", "#/itens/quantidade")
        if self.desconto > self.valor:
            raise ValueError("desconto maior que o valor do item")
        if self.st_anterior and self.mva is not None:
            raise EntradaInvalida(
                "st_anterior não combina com mva: a ST já foi retida antes", "ENT-017", "#/itens/st_anterior"
            )

    @property
    def valor_operacao(self) -> Decimal:
        return self.valor + self.frete + self.seguro + self.outras - self.desconto


@dataclass(frozen=True)
class Nota:
    emitente: Participante
    destinatario: Participante
    itens: list[Item]
    data: date = field(default_factory=date.today)
    # indFinal; sem informar, segue o contribuinte_icms do destinatário
    consumidor_final: bool | None = None
    # sobrescreve o método da UF: unica | dupla | por_dentro | unica_por_dentro
    metodo_difal: str | None = None
    # finNFe: normal | complementar | ajuste | devolucao | credito | debito
    finalidade: str = "normal"
    # vICMSPrevisto (NT 2026.008): ICMS do fornecimento futuro, em nota de débito tipo 06 ou com tpOperGov=4
    icms_previsto: bool = False

    @property
    def so_ibs_cbs(self) -> bool:
        """Nota de crédito e de débito levam só IBS/CBS."""
        return self.finalidade in ("credito", "debito")

    def __post_init__(self):
        if self.finalidade not in FINALIDADES:
            raise EntradaInvalida(
                f"finalidade inválida: {self.finalidade!r} (use {', '.join(sorted(FINALIDADES))})",
                "ENT-012",
                "#/finalidade",
            )
        if not self.itens:
            raise ValueError("a nota precisa de ao menos um item")
        if self.metodo_difal not in (None, "unica", "dupla", "por_dentro", "unica_por_dentro"):
            raise ValueError(f"metodo_difal inválido: {self.metodo_difal!r}")
        if self.consumidor_final is None:
            object.__setattr__(self, "consumidor_final", not self.destinatario.contribuinte_icms)

    @property
    def interestadual(self) -> bool:
        return self.emitente.uf != self.destinatario.uf


@dataclass
class Tributo:
    base: Decimal
    aliquota: Decimal
    valor: Decimal
    cst: str | None = None
    fundamento: str = ""
    extras: dict[str, Decimal | str] = field(default_factory=dict)


@dataclass
class ResultadoItem:
    item: Item
    tributos: dict[str, Tributo]
    icms_previsto: Decimal | None = None

    @property
    def valor_total(self) -> Decimal:
        """Parcela do item no vNF. IBS/CBS ficam de fora em 2026 (NT 2025.002, VB01-10)."""
        t = self.tributos
        acrescimos = sum((t[n].valor for n in ("IPI", "ICMS_ST", "FCP_ST") if n in t), ZERO)
        return self.item.valor_operacao + acrescimos


@dataclass
class ResultadoNota:
    itens: list[ResultadoItem]
    finalidade: str = "normal"

    @property
    def totais(self) -> dict[str, Decimal]:
        soma: dict[str, Decimal] = {}
        for r in self.itens:
            for nome, t in r.tributos.items():
                soma[nome] = soma.get(nome, ZERO) + t.valor
        return soma

    @property
    def bases(self) -> dict[str, Decimal]:
        """Soma da base de cada tributo calculado (vBC, vBCST...); vazio em nota de crédito ou débito."""
        soma: dict[str, Decimal] = {}
        for r in self.itens:
            for nome, t in r.tributos.items():
                soma[nome] = soma.get(nome, ZERO) + t.base
        return soma

    @property
    def componentes(self) -> dict[str, Decimal]:
        """Parcelas do total da NF-e: vProd, vFrete, vSeg, vOutro, vDesc e vICMSDeson (soma do valor desonerado do ICMS)."""
        itens = [r.item for r in self.itens]
        desonerado = (
            r.tributos["ICMS"].extras.get("valor_desonerado", ZERO) for r in self.itens if "ICMS" in r.tributos
        )
        return {
            "produtos": centavos(sum((i.valor for i in itens), ZERO)),
            "frete": centavos(sum((i.frete for i in itens), ZERO)),
            "seguro": centavos(sum((i.seguro for i in itens), ZERO)),
            "outras": centavos(sum((i.outras for i in itens), ZERO)),
            "desconto": centavos(sum((i.desconto for i in itens), ZERO)),
            "icms_desonerado": centavos(sum(desonerado, ZERO)),
        }

    @property
    def valor_nota(self) -> Decimal:
        return sum((r.valor_total for r in self.itens), ZERO)

    def como_dict(self) -> dict:
        """Decimal vira str, para o JSON não perder casa."""

        def limpar(obj):
            if isinstance(obj, Decimal):
                return str(obj)
            if isinstance(obj, Enum):
                return obj.value
            if isinstance(obj, dict):
                return {k: limpar(v) for k, v in obj.items()}
            if isinstance(obj, (list, tuple)):
                return [limpar(v) for v in obj]
            return obj

        aviso = _AVISO_FINALIDADE.get(self.finalidade)
        return limpar(
            {
                "itens": [
                    {
                        "ncm": r.item.ncm,
                        **({"quantidade": r.item.quantidade} if r.item.quantidade is not None else {}),
                        "valor_operacao": centavos(r.item.valor_operacao),
                        "valor_total": centavos(r.valor_total),
                        "tributos": {n: _tributo_como_dict(t) for n, t in r.tributos.items()},
                    }
                    | ({"icms_previsto": centavos(r.icms_previsto)} if r.icms_previsto is not None else {})
                    | {"avisos": _avisos(r, aviso)}
                    for r in self.itens
                ],
                "finalidade": self.finalidade,
                "totais": {n: centavos(v) for n, v in self.totais.items()},
                "bases": {n: centavos(v) for n, v in self.bases.items()},
                "componentes": self.componentes,
                "valor_nota": centavos(self.valor_nota),
            }
        )


def _tributo_como_dict(t: Tributo) -> dict:
    """Base e valor são dinheiro: sempre com duas casas. Alíquota zero sai `0.00`; as demais seguem como foram calculadas."""
    saida = asdict(t)
    # extras em dinheiro; os demais (percentuais, textos) ficam como foram calculados
    for chave in ("valor_operacao", "valor_desonerado", "valor_diferido", "valor_credito", "valor_icms_origem", "icms_proprio_deduzido"):
        if isinstance(saida["extras"].get(chave), Decimal):
            saida["extras"][chave] = centavos(saida["extras"][chave])
    saida["base"], saida["valor"] = centavos(t.base), centavos(t.valor)
    if t.aliquota == 0:
        saida["aliquota"] = centavos(t.aliquota)
    return saida


def _avisos(resultado: ResultadoItem, aviso_da_nota: str | None) -> list[dict[str, str]]:
    """Tudo o que o emissor deve conferir no item: o aviso da nota e o `extras.conferir` de cada tributo."""
    avisos = [{"tributo": "NOTA", "aviso": aviso_da_nota}] if aviso_da_nota else []
    for nome, t in resultado.tributos.items():
        if t.extras.get("conferir"):
            avisos.append({"tributo": nome, "aviso": t.extras["conferir"]})
    return avisos


def D(valor) -> Decimal:
    """float passa por repr: 0.1 vira Decimal('0.1'), não 0.1000000000000000055."""
    if isinstance(valor, Decimal):
        return valor
    if isinstance(valor, float):
        return Decimal(repr(valor))
    return Decimal(valor)


def centavos(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def pct(valor: Decimal) -> Decimal:
    return valor / CEM
