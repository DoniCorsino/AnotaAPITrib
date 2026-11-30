"""Entrada e saída. Dinheiro e percentual em Decimal; 18 é 18%."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum

ZERO = Decimal(0)
CEM = Decimal(100)


def D(valor) -> Decimal:
    """float passa por repr: 0.1 vira Decimal('0.1'), não 0.1000000000000000055."""
    if isinstance(valor, Decimal):
        return valor
    if isinstance(valor, float):
        return Decimal(repr(valor))
    try:
        return Decimal(valor)
    except InvalidOperation:
        raise ValueError(f"número inválido: {valor!r}") from None


def centavos(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def pct(valor: Decimal) -> Decimal:
    return valor / CEM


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


# destinatário no exterior: exportação
EXTERIOR = "EX"


class EntradaInvalida(ValueError):
    """Entrada recusada, com código estável (ENT-xxx), o campo e o caminho dele no JSON (pointer)."""

    def __init__(self, mensagem: str, codigo: str, campo: str | None = None, pointer: str | None = None):
        super().__init__(mensagem)
        self.codigo, self.campo, self.pointer = codigo, campo, pointer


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

    def __post_init__(self):
        object.__setattr__(self, "uf", self.uf.upper())
        if self.uf not in UFS and self.uf != EXTERIOR:
            raise EntradaInvalida(f"UF inválida: {self.uf!r}", "ENT-001", "uf")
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
                raise EntradaInvalida(f"{nome} deve estar entre 0 e 100", "ENT-002", nome)
            object.__setattr__(self, nome, valor)


@dataclass(frozen=True)
class MonofasicoICMS:
    """ICMS monofásico sobre combustíveis (ad rem, Conv. ICMS 199/2022): o valor é quantidade × alíquota por unidade.

    `ad_rem` é informada: este cálculo não consulta a tabela de alíquotas, que muda por ato do Confaz.
    cst `02`: monofásico próprio; cst `61`: cobrado anteriormente (só informa o valor retido, nada a recolher).
    """

    quantidade: Decimal  # qBCMono (02) ou qBCMonoRet (61), na unidade tributável (litros, kg)
    ad_rem: Decimal  # R$ por unidade
    cst: str = "02"

    def __post_init__(self):
        if self.cst not in ("02", "61"):
            raise EntradaInvalida(
                f"icms_monofasico.cst {self.cst!r} não suportado (use 02 ou 61)", "ENT-016", "icms_monofasico/cst"
            )
        for nome in ("quantidade", "ad_rem"):
            valor = D(getattr(self, nome))
            if valor < 0:
                raise EntradaInvalida(f"icms_monofasico.{nome} não pode ser negativo", "ENT-016", f"icms_monofasico/{nome}")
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
    # código da base (conv52_91_anexo_i...) ou Beneficio
    beneficio: Beneficio | str | None = None
    # monofasico (CST 04) | aliquota_zero (06) | isenta (07) | suspensao (09)
    pis_cofins: str | None = None
    # ICMS monofásico de combustíveis: no lugar do ICMS ad valorem
    icms_monofasico: MonofasicoICMS | None = None
    # mercadoria que já veio com o ICMS-ST cobrado anteriormente (CST 60; CSOSN 500 no Simples): sem ICMS nem ST nesta venda
    st_anterior: bool = False
    # informativa; valor continua sendo o total do item (vProd)
    quantidade: Decimal | None = None

    def __post_init__(self):
        if self.st_anterior and (self.mva is not None or self.icms_monofasico):
            raise EntradaInvalida(
                "st_anterior não combina com mva nem com icms_monofasico: a ST já foi cobrada antes",
                "ENT-017",
                "st_anterior",
            )
        if self.pis_cofins not in (None, "monofasico", "aliquota_zero", "isenta", "suspensao"):
            raise EntradaInvalida(f"pis_cofins inválido: {self.pis_cofins!r}", "ENT-003", "pis_cofins")
        ncm = self.ncm.replace(".", "").strip()
        if len(ncm) != 8 or not ncm.isdigit():
            raise EntradaInvalida(f"NCM deve ter 8 dígitos: {self.ncm!r}", "ENT-004", "ncm")
        object.__setattr__(self, "ncm", ncm)
        if self.origem not in range(9):
            raise EntradaInvalida(f"origem deve ser de 0 a 8: {self.origem!r}", "ENT-005", "origem")
        for nome in ("valor", "frete", "seguro", "outras", "desconto", "aliquota_ipi", "aliquota_icms", "mva", "quantidade"):
            if (v := getattr(self, nome)) is not None:
                v = D(v)
                if v < 0:
                    raise EntradaInvalida(f"{nome} não pode ser negativo", "ENT-006", nome)
                object.__setattr__(self, nome, v)
        if self.quantidade is not None and self.quantidade == 0:
            raise EntradaInvalida("quantidade deve ser maior que zero", "ENT-006", "quantidade")
        if self.desconto > self.valor:
            raise EntradaInvalida("desconto maior que o valor do item", "ENT-007", "desconto")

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
    # sobrescreve o método da UF: unica | dupla | por_dentro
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
                "finalidade",
            )
        if not self.itens:
            raise EntradaInvalida("a nota precisa de ao menos um item", "ENT-008", "itens")
        if self.emitente.uf == EXTERIOR:
            raise EntradaInvalida(
                "o emitente não pode ser do exterior (EX): EX vale só como destino, em exportação",
                "ENT-009",
                "emitente/uf",
            )
        if self.metodo_difal not in (None, "unica", "dupla", "por_dentro"):
            raise EntradaInvalida(f"metodo_difal inválido: {self.metodo_difal!r}", "ENT-010", "metodo_difal")
        if self.consumidor_final is None:
            object.__setattr__(self, "consumidor_final", not self.destinatario.contribuinte_icms)

    @property
    def exportacao(self) -> bool:
        return self.destinatario.uf == EXTERIOR

    @property
    def interestadual(self) -> bool:
        return self.emitente.uf != self.destinatario.uf and not self.exportacao


@dataclass
class Tributo:
    base: Decimal
    aliquota: Decimal
    valor: Decimal
    cst: str | None = None
    fundamento: str = ""
    extras: dict[str, Decimal | str] = field(default_factory=dict)


def _din(valor: Decimal) -> Decimal:
    """Dinheiro na saída: sempre duas casas ("0.00", nunca "0")."""
    return valor.quantize(Decimal("0.01"))


def _tributo_dict(t: Tributo) -> dict:
    d = asdict(t)
    d["base"], d["valor"] = _din(t.base), _din(t.valor)
    return d


@dataclass
class ResultadoItem:
    item: Item
    tributos: dict[str, Tributo]
    icms_previsto: Decimal | None = None

    @property
    def avisos(self) -> list[dict[str, str]]:
        """O que conferir, uma vez por texto: PIS e COFINS com o mesmo aviso saem como "PIS/COFINS"."""
        por_texto: dict[str, list[str]] = {}
        for nome, t in self.tributos.items():
            if texto := t.extras.get("conferir"):
                por_texto.setdefault(texto, []).append(nome)
        return [{"tributo": "/".join(nomes), "aviso": texto} for texto, nomes in por_texto.items()]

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
        """Soma da base de cada tributo (vBC, vBCST etc. do total da NF-e)."""
        soma: dict[str, Decimal] = {}
        for r in self.itens:
            for nome, t in r.tributos.items():
                soma[nome] = soma.get(nome, ZERO) + t.base
        return soma

    @property
    def componentes(self) -> dict[str, Decimal]:
        """Parcelas do valor da nota: vProd, vFrete, vSeg, vOutro, vDesc e o ICMS desonerado (vICMSDeson)."""
        itens = [r.item for r in self.itens]
        desonerado = sum(
            (D(r.tributos["ICMS"].extras.get("valor_desonerado", 0)) for r in self.itens if "ICMS" in r.tributos), ZERO
        )
        return {
            "produtos": sum((i.valor for i in itens), ZERO),
            "frete": sum((i.frete for i in itens), ZERO),
            "seguro": sum((i.seguro for i in itens), ZERO),
            "outras": sum((i.outras for i in itens), ZERO),
            "desconto": sum((i.desconto for i in itens), ZERO),
            "icms_desonerado": desonerado,
        }

    @property
    def valor_nota(self) -> Decimal:
        return sum((r.valor_total for r in self.itens), ZERO)

    @property
    def _aviso_finalidade(self) -> list[dict[str, str]]:
        texto = _AVISO_FINALIDADE.get(self.finalidade)
        return [{"tributo": "NOTA", "aviso": texto}] if texto else []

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

        return limpar(
            {
                "itens": [
                    {
                        "ncm": r.item.ncm,
                        **({"quantidade": r.item.quantidade} if r.item.quantidade is not None else {}),
                        "valor_operacao": _din(r.item.valor_operacao),
                        "valor_total": _din(r.valor_total),
                        "tributos": {n: _tributo_dict(t) for n, t in r.tributos.items()},
                        # o que o emissor deve conferir, sem precisar abrir cada tributo
                        "avisos": r.avisos + self._aviso_finalidade,
                    }
                    | ({"icms_previsto": _din(r.icms_previsto)} if r.icms_previsto is not None else {})
                    for r in self.itens
                ],
                "finalidade": self.finalidade,
                "totais": {n: _din(v) for n, v in self.totais.items()},
                "bases": {n: _din(v) for n, v in self.bases.items()},
                "componentes": {n: _din(v) for n, v in self.componentes.items()},
                "valor_nota": _din(self.valor_nota),
            }
        )
