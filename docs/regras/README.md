# Regras de cálculo (NF-e)

![Python](https://img.shields.io/badge/python-3.10%E2%80%933.13-3776ab)
![Dependências](https://img.shields.io/badge/depend%C3%AAncias-nenhuma-success)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

Biblioteca Python, sem dependências, que calcula os tributos de uma NF-e de mercadoria e audita NF-es já emitidas.

- **Calcula** IPI, ICMS próprio, FCP, DIFAL, ICMS-ST, benefícios fiscais, PIS/COFINS e IBS/CBS (Reforma Tributária).
- **Audita** um XML de NF-e: confere a conta do próprio XML e recalcula pela legislação.
- **Informa a fonte**: cada valor traz base, alíquota, CST/CSOSN e o fundamento legal.
- **Versiona a legislação**: toda regra tem vigência. A mesma nota calculada com outra data usa a regra daquela data.

> *English: a dependency-free Python library for Brazilian goods-invoice (NF-e) taxes. Docs are in Portuguese because the domain is.*

---

## Índice

1. [Começo rápido](#começo-rápido)
2. [API](#api)
3. [Arquitetura](#arquitetura)
4. [Fontes dos dados](#fontes-dos-dados)
5. [Como cada tributo é calculado](#como-cada-tributo-é-calculado)
6. [Payload: o que a biblioteca espera](#payload-o-que-a-biblioteca-espera)
7. [Auditoria de NF-e](#auditoria-de-nf-e)
8. [Limites](#limites)
9. [Licença](#licença)

---

## Começo rápido

Requer Python 3.12. As dependências estão em `requirements.txt`; as regras de cálculo em si usam só a biblioteca padrão. Rode na raiz do repositório.

```python
from datetime import date
from app.comum.dominio import Item, Nota, Participante
from app.tributos.calculo import calcular

nota = Nota(
    emitente=Participante("SP", regime="real", industria=True),
    destinatario=Participante("RJ", contribuinte_icms=False),  # consumidor final
    itens=[Item(ncm="8471.30.12", valor="1000.00")],
    data=date(2026, 10, 23),
)
for nome, t in calcular(nota).itens[0].tributos.items():
    print(f"{nome:9} {t.base:>8} × {t.aliquota:>4}% = {t.valor:>7}  CST {t.cst or '-':4} {t.fundamento}")
```

```
IPI        1000.00 ×   15% =  150.00  CST 50   TIPI (Decreto 11.158/2022), NCM 84713012
ICMS       1150.00 ×   12% =  138.00  CST 00   Res. Senado 22/1989
DIFAL      1150.00 ×   20% =   92.00  CST -    EC 87/2015, LC 190/2022; base única em RJ (Consulta SEFAZ-RJ 69/2024); alíquota modal de RJ (Lei RJ 10.253/2023 (art. 14 da Lei 2.657/1996); FECP: LC 210/2023)
FCP_DIFAL  1150.00 ×    2% =   23.00  CST -    FCP de RJ
PIS         862.00 × 1.65% =   14.22  CST 01   não cumulativo (Leis 10.637/2002 e 10.833/2003); base sem o ICMS (STF, Tema 69)
COFINS      862.00 ×  7.6% =   65.51  CST 01   não cumulativo (Leis 10.637/2002 e 10.833/2003); base sem o ICMS (STF, Tema 69)
```

Leitura do exemplo:

- O IPI entra na base do ICMS porque o destino é consumidor final.
- O DIFAL e o FCP do RJ vão para o destino.
- PIS e COFINS saem sobre o valor sem o ICMS.
- IBS e CBS não são calculados aqui: vêm da calculadora da Receita (o app chama por HTTP).

![Cálculo de uma venda de SP a consumidor final no RJ](https://raw.githubusercontent.com/xhinzz/tributos-br/main/docs/img/consumidor_final.svg)

<sub>Prints gerados pelo cálculo real por `scripts/gerar_imagens.py`.</sub>

---

## API

Não há servidor HTTP. A API é a biblioteca Python. Para usar em outra linguagem (C#, Java, PHP), use a [linha de comando](#payload-o-que-a-biblioteca-espera), que recebe e devolve JSON.

### Funções públicas

As funções de CNPJ ficam no módulo `cnpj`: `from app.comum import cnpj`.

| Função | Recebe | Devolve | O que faz |
|---|---|---|---|
| `calcular(nota)` | `Nota` | `ResultadoNota` | Calcula todos os tributos de todos os itens |
| `auditar(xml, regime=None)` | caminho ou conteúdo do XML | `Relatorio` | Confere o XML e recalcula cada item |
| `sugerir_beneficios(ncm, data)` | NCM e data | lista de `(código, descrição, critério)` | Lista os benefícios de convênio que cobrem o NCM |
| `sugerir_cclass_trib(ncm, data)` | NCM e data | lista de `(cClassTrib, descrição)` | Lista os cClassTrib do IBS/CBS que cobrem o NCM |
| `cnpj.valido(cnpj)` | texto | `bool` | Valida CNPJ numérico e alfanumérico |
| `cnpj.participante(cnpj, regime=...)` | CNPJ | `Participante` | Preenche UF e Simples pela BrasilAPI (faz chamada de rede) |

### Objetos de entrada

| Objeto | Para que serve |
|---|---|
| `Nota(emitente, destinatario, itens, data, consumidor_final, metodo_difal)` | A operação inteira |
| `Participante(uf, regime, contribuinte_icms, industria, aliquota_credito_sn, cnpj, zfm)` | Emitente ou destinatário |
| `Item(ncm, valor, ...)` | Um item da nota, com frete, desconto, CEST, benefício etc. |
| `Beneficio(tratamento, percentual, cbenef, fundamento, reducao_destino)` | Benefício que a base não traz |
| `Regime` | `simples`, `presumido` ou `real` |
| `Tratamento` | `reducao_base`, `isencao`, `nao_tributada` ou `diferimento` |

### Objetos de saída

| Objeto | Conteúdo |
|---|---|
| `ResultadoNota` | `itens` (lista de `ResultadoItem`), `totais` (soma por tributo), `valor_nota` (vNF), `como_dict()` |
| `ResultadoItem` | `item`, `tributos` (dicionário nome → `Tributo`), `valor_total` |
| `Tributo` | `base`, `aliquota`, `valor`, `cst`, `fundamento`, `extras` |
| `Relatorio` | `chave`, `achados`, `ok`, `como_dict()` |
| `Achado` | `tipo` (`conta`, `regra` ou `aviso`), `item`, `campo`, `nota`, `esperado`, `detalhe` |

Valores e percentuais aceitam `str`, `int`, `Decimal` ou `float` (o `float` é convertido por `repr`, sem herdar o erro binário). Percentual é escrito como na lei: `18` é 18%.

---

## Arquitetura

Visão em camadas. Cada seta é uma chamada.

```mermaid
flowchart TB
    subgraph ENTRADAS["Entradas"]
        API["API HTTP<br/>POST /v1/calcular"]
        CLI["CLI<br/>python -m app, JSON ou XML"]
    end

    subgraph NUCLEO["Núcleo"]
        CALC["tributos/calculo.py<br/>orquestra item a item"]
        AUD["auditoria/auditoria.py<br/>conta do XML + recálculo"]
    end

    subgraph TRIBUTOS["Um módulo por tributo, na ordem da base"]
        IPI["tributos/ipi/"]
        ICMS["tributos/icms/<br/>ICMS próprio e benefícios"]
        ST["tributos/st/"]
        DIFAL["tributos/difal/"]
        PC["tributos/pis_cofins/"]
        IBS["tributos/ibs_cbs/<br/>chama a Receita"]
    end

    TAB["tabelas.py de cada módulo<br/>consulta com vigência"]
    DADOS[("dados/*.csv<br/>em cada módulo e em comum/")]
    MOD["comum/dominio.py<br/>Nota, Item, Participante,<br/>Beneficio, Tributo, Resultado"]
    CNPJ["comum/cnpj.py"]

    API --> CALC
    CLI --> CALC
    CLI --> AUD
    AUD --> CALC
    CALC --> IPI --> ICMS --> PC
    ICMS --> ST
    ICMS --> DIFAL
    IPI & ICMS & ST & PC --> TAB
    TAB --> DADOS
    CALC -.-> MOD
    AUD -.-> MOD
    API --> IBS
```

Regra de dependência: a entrada chama `calculo` ou `auditoria`; esses chamam os módulos de tributo; os módulos de tributo leem os CSVs só pelo `tabelas.py` do próprio módulo (ou por `comum/` quando mais de um tributo usa a tabela). `st/` e `difal/` importam só de `comum/`; `icms/calculo.py` chama os dois. `comum/` não depende de ninguém. O mapa completo, com "quero mudar X, abra Y", está em [mapa-do-codigo.md](../mapa-do-codigo.md).

### Módulos

| Módulo | O que faz |
|---|---|
| `comum/dominio.py` | Define os tipos de entrada e saída. Tudo é `Decimal`. `centavos()` arredonda para 2 casas (meio para cima). `pct()` converte 18 em 0,18. `ResultadoNota.como_dict()` gera o JSON |
| `tributos/calculo.py` | **Orquestrador local.** Para cada item, chama IPI, ICMS e PIS/COFINS nessa ordem, passando a base já reduzida pelo tributo anterior. O IBS/CBS vem da Receita (`tributos/ibs_cbs/`) |
| `tributos/ipi/calculo.py` | `calcular`: decide se há IPI (indústria, fora do Simples), pega a alíquota na TIPI e marca CST 50, 51, 53 ou 99 |
| `tributos/icms/calculo.py` | `calcular`: ICMS próprio (interestadual ou interno), FCP e benefício; chama `st/` e `difal/`. Internamente: `_proprio` (regime normal), `_simples` (CSOSN), `_beneficio` |
| `tributos/st/calculo.py` | `calcular`: base com MVA, ICMS-ST e FCP-ST |
| `tributos/difal/calculo.py` | `calcular`: DIFAL pelos métodos única, dupla, por dentro e única por dentro |
| `comum/icms_comum.py` | `aliquota_interna` (alíquota da UF ou do produto), `Aplicado` e `avisar`, usados por ICMS, DIFAL e ST |
| `tributos/pis_cofins/calculo.py` | `calcular`: escolhe a alíquota pelo regime, trata monofásico e isenções, e tira o ICMS da base |
| `tributos/ibs_cbs/` | Fala com as calculadoras da Receita: `regime.py`, `roteamento.py`, `receita.py` e `payloads.py` |
| `tributos/*/tabelas.py`, `comum/ufs.py`, `comum/aliquotas_produto.py` | Pontos de leitura dos CSVs. Cada função recebe a data e devolve só a linha vigente: `dados_uf`, `aliquota_tipi`, `regra`, `mva`, `acordo_st`, `monofasico`, `aliquota_produto`, `cclass_trib`, `no_anexo_lc214`, `conferir_cest` |
| `auditoria/auditoria.py` | `auditar`: lê o XML com ou sem `nfeProc` e namespace, roda a conta (`conta`), monta a nota equivalente e recalcula com `calcular` (`regra`), e gera avisos (`aviso`) |
| `comum/cnpj.py` | Validação dos dígitos (numérico e alfanumérico) e consulta à BrasilAPI |
| `api/cli.py` | CLI (`__main__.py` só chama `main`). Decide se a entrada é XML (audita) ou JSON (calcula) |
| `comum/entrada.py` | `nota_de_dict` converte o JSON em `Nota` |
| `api/` | API HTTP: `main.py` monta o app, `api/` tem as rotas e `erros.py` os erros de entrada |

---

## Fontes dos dados

Todo CSV em `dados/` (de cada módulo e de `comum/`) tem `vigencia_inicio` (e `vigencia_fim`, quando aplicável) e uma coluna de fonte. Há dois tipos de tabela:

- **Baixadas de fonte oficial por script.** Não se digita nada.
- **Curadas à mão.** Cada linha cita o ato. Atualizar é acrescentar uma linha com nova vigência.

| Arquivo | Conteúdo | Origem | Como atualiza |
|---|---|---|---|
| `tributos/ipi/dados/tipi.csv` | NCM, EX e alíquota de IPI | TIPI da Receita Federal | `scripts/atualizar_tipi.py` |
| `tributos/st/dados/cest.csv` | CEST × NCM × segmento | Conv. ICMS 142/2018 (CONFAZ) | `scripts/atualizar_convenios.py` |
| `comum/dados/listas/conv52_91_anexo_i.csv`, `..._ii.csv` | NCMs da carga reduzida | Conv. ICMS 52/1991 (CONFAZ) | `scripts/atualizar_convenios.py` |
| `tributos/ibs_cbs/dados/cclass_trib.csv` | 173 cClassTrib, redução de IBS e CBS | Portal da NF-e (planilha da NT 2025.002) | `scripts/atualizar_reforma.py` |
| `comum/dados/listas/lc214_anexo_*.csv` | NCMs dos anexos da LC 214 | LC 214/2025 (Planalto) | `scripts/atualizar_reforma.py` |
| `comum/dados/listas/lei10485_anexo_*.csv` | NCMs de autopeças (Lei 10.485) | Lei 10.485/2002 (Planalto) | `scripts/atualizar_monofasicos.py` |
| `tributos/pis_cofins/dados/pis_cofins_monofasico.csv` | NCMs e alíquotas do monofásico | Leis 10.147, 10.485, 9.718 e outras | `scripts/atualizar_monofasicos.py` (autopeças) e manual (demais) |
| `comum/dados/ufs.csv` | Alíquota modal, FCP e método do DIFAL por UF | Lei de ICMS, RICMS e normas estaduais | Manual |
| `tributos/icms/dados/beneficios.csv` | Regras de benefício (redução, isenção, diferimento) | Convênios 52/91 e 100/97, manual para o resto | Manual |
| `tributos/st/dados/mva.csv` | MVA por UF de destino e CEST | Portarias estaduais (ex.: SP, Portarias SRE 88/2025 e 32/2026) | Manual |
| `tributos/st/dados/st_acordos.csv` | Signatários e exceções dos acordos de ST | Convênios e protocolos do CONFAZ | Manual |
| `comum/dados/aliquotas_produto.csv` | Alíquota interna própria de produto (SP, MG, PR, RJ) | RICMS de cada UF, artigo por artigo | Manual |

Mudança de alíquota é uma linha nova com `vigencia_inicio`. Não é alteração de código. Notas antigas continuam usando a regra da época.

O que é "código da Receita" e o que é "código próprio" no repositório:

- **Oficial (dados):** as tabelas acima, reproduzidas dos atos.
- **Próprio (código):** as regras que combinam essas tabelas, em `tributos/` (`icms/`, `st/`, `difal/`, `ipi/`, `pis_cofins/`, `ibs_cbs/` e `calculo.py`) e em `auditoria/`. Cada regra cita o artigo no comentário.

---

## Como cada tributo é calculado

A ordem importa, porque cada tributo entra ou sai da base do seguinte.

```mermaid
flowchart LR
    V["valor da operação<br/>produto + frete + seguro<br/>+ outras − desconto"] --> IPI
    IPI -->|"entra se consumidor final"| ICMS["ICMS próprio<br/>+ FCP"]
    IPI -->|"sempre entra"| ST["ICMS-ST<br/>(MVA)"]
    ICMS -->|"deduzido"| ST
    ICMS -->|"interestadual a<br/>não contribuinte"| DIFAL["DIFAL<br/>+ FCP destino"]
    ICMS -->|"sai da base<br/>(Tema 69)"| PIS["PIS / COFINS"]
    ICMS & DIFAL & PIS -->|"saem da base<br/>(LC 214, art. 12)"| IBS["IBS / CBS"]
    B(["benefício<br/>redução · isenção · diferimento"]) -.-> ICMS
    B -.->|"redução no destino"| DIFAL
    B -.-> ST
```

### Tributo por regime

| Tributo | Simples Nacional | Presumido | Real |
|---|---|---|---|
| **IPI** | Sem destaque (CST 99, recolhido no DAS) | Destaca, se o emitente é industrial | Destaca, se o emitente é industrial |
| **ICMS próprio** | CSOSN 101 (com crédito, se informado), 102, 201 e 202 (com ST), 400 (não tributada) | CST 00, 20, 40, 41, 51 | CST 00, 20, 40, 41, 51 |
| **FCP** | Não destacado | Destacado na operação interna | Destacado na operação interna |
| **ICMS-ST** | CSOSN 201 ou 202 | CST 10, 30, 70 ou 90 | CST 10, 30, 70 ou 90 |
| **DIFAL** | Não calcula (STF, ADI 5.464) | Calcula | Calcula |
| **PIS / COFINS** | Não calcula (CST 49, recolhido no DAS) | 0,65% + 3% cumulativo (Lei 9.718/1998) | 1,65% + 7,6% não cumulativo (Leis 10.637 e 10.833) |
| **IBS / CBS** | Não calcula em 2026 (LC 214, art. 348, III, c) | Calcula | Calcula |

Para 2027 em diante, o IPI da maioria dos produtos vai a zero (EC 132, CST 51), e PIS e COFINS deixam de ser calculados (ADCT, art. 126). O IBS/CBS segue.

### IPI

1. Sem IPI se o emitente não é industrial ou equiparado.
2. Simples: CST 99, sem destaque.
3. Se o item traz `aliquota_ipi`, ela vale. Senão, busca a alíquota na TIPI pelo NCM e EX.
4. NCM "NT" na TIPI: CST 53. Alíquota zero: CST 51.
5. Caso contrário: `IPI = valor da operação × alíquota`, CST 50.

### ICMS próprio

**Alíquota interestadual** (`aliquota_interestadual`):

- 4% se a origem é 1, 2, 3 ou 8 (importada ou com conteúdo importado acima de 40%, Res. Senado 13/2012).
- 7% quando a origem é MG, PR, RJ, RS, SC ou SP e o destino é outra UF fora dessa lista, como N, NE, CO e ES (Res. Senado 22/1989).
- 12% nos demais casos.

**Alíquota interna** (`_interna`), nesta ordem:

1. `aliquota_icms` informada no item.
2. Alíquota própria do produto na UF (só SP, MG, PR e RJ, e só para os NCMs que a norma identifica).
3. Alíquota modal da UF (`ufs.csv`).

**Base e valor:**

```
base      = (valor + frete + seguro + outras − desconto) + IPI, se consumidor final
            (CF art. 155, §2º, XI: IPI fora da base só entre contribuintes que revendem ou industrializam)
base      = base × (1 − redução, se houver benefício de redução de base)
ICMS      = base × alíquota
```

**Regime normal (Presumido e Real)** usa CST 00 (tributada integral), 20 (com redução), 40 (isenta), 41 (não tributada) ou 51 (diferido). O diferimento calcula o valor diferido (`valor_diferido`) e recolhe o resto.

**Simples** (`_simples`): ICMS vai no DAS, sem destaque. CSOSN 101 só tem crédito quando `aliquota_credito_sn` está informada, o destinatário não é do Simples e a venda não é a consumidor final (LC 123, art. 23).

### FCP

- Só na operação interna, quando há ICMS.
- `FCP = base × alíquota de FCP da UF`. Nas interestaduais não há FCP de origem.

### DIFAL

Vale quando a operação é interestadual, o destinatário é consumidor final e não contribuinte, e o emitente não é do Simples (EC 87/2015, LC 190/2022, ADI 5.464).

O método depende da UF (`ufs.csv`), ou do parâmetro `metodo_difal` da nota. Com V = base cheia, A_d = alíquota interna do destino, A_o = alíquota interestadual e ICMS_o = ICMS de origem:

| Método | Base do DIFAL | DIFAL |
|---|---|---|
| `unica` | V | V × A_d − ICMS_o |
| `dupla` | (V − ICMS_o) ÷ (1 − A_d) | base × A_d − ICMS_o |
| `por_dentro` | (V − ICMS_o) ÷ (1 − A_d) | base × (A_d − A_o) |

Exemplo com R$ 1.000 de SP (7%) para uma UF de 20%: única 130,00; dupla 162,50; por dentro 151,13. O FCP do destino sai à parte (`FCP_DIFAL`).

Quando a UF não tem método confirmado em fonte oficial, o resultado traz `extras["conferir"]`.

### ICMS-ST

Entra quando o destinatário é contribuinte que vai revender. Em operação interestadual, só se as duas UFs são signatárias do acordo do segmento do CEST (Conv. 142/2018, cl. 2ª).

**MVA**, nesta ordem: `mva` do item; tabela `mva.csv` da UF de destino; MVA do próprio acordo. Se a ST é devida e não há MVA, o cálculo recusa (`ValueError`) em vez de sair sem ST.

**Ajuste da MVA** nas interestaduais, exceto para remetente do Simples e quando a alíquota interna do destino não é maior que a interestadual (Prot. 41/2008, §7º):

```
MVA_ajustada = ((1 + MVA) × (1 − A_o) ÷ (1 − A_d) − 1)
```

**Base e valor da ST:**

```
base_ST   = (valor + IPI) × (1 − redução de destino) × (1 + MVA_ajustada)
ICMS_ST   = base_ST × A_d − ICMS próprio
FCP_ST    = base_ST × FCP_d − FCP próprio
```

Combustíveis e cigarros têm base por preço (PMPF, preço sugerido). Essa base não é calculada e a biblioteca recusa.

### Benefícios fiscais

Benefício não é aplicado sozinho. O enquadramento depende de condições que só o emitente conhece (destinação, registro no MAPA, descrição do produto). Você declara o código da regra, e a biblioteca confere NCM, operação, alíquota e vigência antes de calcular.

| Tratamento | CST / CSOSN | Efeito |
|---|---|---|
| `reducao_base` | 20 (regime normal) | Base reduzida; o valor desonerado sai em `extras` |
| `isencao` | 40 | Sem ICMS |
| `nao_tributada` | 41 | Sem ICMS |
| `diferimento` | 51 | Parte do ICMS é diferida (`valor_diferido`) |

A redução que o destino aplica (`reducao_destino`) entra no DIFAL e na ST quando a regra também vale lá (Conv. 52/91, cl. 5ª).

### PIS / COFINS

- **Simples:** CST 49, zero.
- **Regra normal:** base = valor da operação − ICMS próprio (STF, Tema 69). Alíquota do regime (ver tabela acima).
- **Monofásico** (por NCM, em `pis_cofins_monofasico.csv`): alíquota concentrada no fabricante ou importador (CST 02) e zero na revenda (CST 04). Se o emitente é revendedor, a biblioteca usa a alíquota da revenda.
- **Isenção, alíquota zero, suspensão:** via `pis_cofins` no item (CST 06, 07 ou 09).

### IBS / CBS

Começa em 2026. No Simples em 2026 a calculadora da Receita só tem vigência de NF-e a partir de 2027, então a API a chama com a data 2027-01-01 e devolve `data_calculo`. O valor é informativo (alíquota de teste de 2026, sem recolhimento): o que o contribuinte paga continua sendo o DAS. Se o destaque no XML é obrigatório ou opcional para o Simples (LC 214, art. 348, III, c; NT 2026.005) está para confirmar com o contador.

```
base      = valor da operação − (ICMS + FCP + DIFAL + FCP_DIFAL + PIS + COFINS)
            (art. 12, §2º, II e V da LC 214; o IPI já não está no valor da operação)
alíq_efet = alíquota × (1 − redução do cClassTrib), com 4 casas (NT 2025.002, UB28-10)
valor     = base × alíq_efet
```

Alíquotas de 2026: CBS 0,9%, IBS UF 0,1%, IBS municipal 0%. O cClassTrib (padrão `000001`, tributação integral) define a redução e o CST. Quando o cClassTrib aponta um anexo da LC 214, o NCM é conferido na lista do anexo. Fora da lista, sai `extras["conferir"]`.

Não são calculados ainda: diferimento (CST 510 e 515), monofásico de combustíveis e alíquota fixa. Para esses casos, o cálculo recusa (`ValueError`).

### Valor da nota

```
vNF = valor da operação + IPI + ICMS-ST + FCP-ST
```

IBS e CBS ficam fora do vNF em 2026 (NT 2025.002, VB01-10).

---

## Payload: o que a biblioteca espera

A CLI e a biblioteca usam o mesmo formato. Na CLI, o JSON vai num arquivo ou no stdin. Em Python, cada chave vira o argumento do objeto correspondente.

```json
{
  "data": "2026-10-23",
  "consumidor_final": true,
  "metodo_difal": null,
  "emitente": {
    "uf": "SP",
    "regime": "presumido",
    "industria": true,
    "contribuinte_icms": true,
    "aliquota_credito_sn": null,
    "cnpj": null
  },
  "destinatario": {
    "uf": "RJ",
    "regime": "real",
    "contribuinte_icms": false
  },
  "itens": [
    {
      "ncm": "84713012",
      "valor": "1000.00",
      "origem": 0,
      "frete": "0",
      "seguro": "0",
      "outras": "0",
      "desconto": "0",
      "cest": null,
      "ex_tipi": "",
      "descricao": "Notebook",
      "aliquota_ipi": null,
      "aliquota_icms": null,
      "mva": null,
      "beneficio": "conv52_91_anexo_i",
      "pis_cofins": null,
      "cclass_trib": "000001"
    }
  ]
}
```

Só `emitente`, `destinatario` e `itens` (com `ncm` e `valor`) são obrigatórios. O resto tem default.

### Nota

| Campo | Tipo | Default | Descrição |
|---|---|---|---|
| `data` | `AAAA-MM-DD` | hoje | Data da operação. Escolhe a vigência de todas as regras |
| `emitente` | objeto | obrigatório | Ver abaixo |
| `destinatario` | objeto | obrigatório | Ver abaixo |
| `itens` | lista | obrigatório (ao menos 1) | Ver abaixo |
| `consumidor_final` | bool | `not destinatario.contribuinte_icms` | Indicador de consumidor final (indFinal) |
| `metodo_difal` | `unica`, `dupla`, `por_dentro` ou `null` | `null` (usa o da UF) | Sobrescreve o método do DIFAL |

### Participante (`emitente` e `destinatario`)

| Campo | Tipo | Default | Descrição |
|---|---|---|---|
| `uf` | sigla de 2 letras | obrigatório | UF válida (27 opções) |
| `regime` | `simples`, `presumido` ou `real` | `real` | Regime do emitente. Para o destinatário, só afeta o crédito do Simples |
| `contribuinte_icms` | bool | `true` | Se o destinatário é contribuinte. Falso vira DIFAL |
| `industria` | bool | `false` | Industrial ou equiparado: destaca IPI |
| `aliquota_credito_sn` | número | `null` | Alíquota de crédito do Simples (LC 123, art. 23) |
| `cnpj` | texto | `null` | Informativo. Não entra no cálculo |
| `zfm` | bool | `false` | Destinatário na Zona Franca de Manaus, com SUFRAMA (só `AM`). ICMS isento (CST 40, venda interestadual) e PIS/COFINS a zero (CST 06), com a frase da Lei 10.996/2004 em `extras.inf_adic`. IPI segue tributado. `beneficio` e `pis_cofins` do item têm precedência |

### Item

| Campo | Tipo | Default | Descrição |
|---|---|---|---|
| `ncm` | 8 dígitos (com ou sem pontos) | obrigatório | Classificação fiscal |
| `valor` | número | obrigatório | Valor do produto (vProd) |
| `origem` | 0 a 8 | `0` | Origem da mercadoria (tabela da NF-e) |
| `frete`, `seguro`, `outras` | número | `0` | Entram na base do ICMS |
| `desconto` | número | `0` | Desconto incondicional. Não pode passar de `valor` |
| `cest` | 7 dígitos | `null` | Conferido contra o NCM no Conv. 142/2018. Liga a ST |
| `ex_tipi` | texto | `""` | EX da TIPI |
| `descricao` | texto | `""` | Usado nos avisos |
| `aliquota_ipi` | número | `null` | Substitui a alíquota da TIPI |
| `aliquota_icms` | número | `null` | Substitui a alíquota interna |
| `mva` | número | `null` | MVA informada. Liga a ST |
| `mva_ajustada` | booleano | `false` | `true`: a `mva` já é a aplicada (`pMVAST` do XML) e não é ajustada de novo |
| `beneficio` | código (texto) ou objeto | `null` | Código de regra da base (ex.: `conv52_91_anexo_i`) ou objeto `Beneficio` |
| `pis_cofins` | `monofasico`, `aliquota_zero`, `isenta`, `suspensao` ou `null` | `null` | Situação de PIS/COFINS sem incidência |
| `cclass_trib` | 6 dígitos | `000001` | Classificação tributária do IBS/CBS |

Objeto `beneficio` (quando o benefício não está na base):

```json
{
  "tratamento": "reducao_base",
  "percentual": "41.67",
  "cbenef": "PR830001",
  "fundamento": "RICMS/PR, Anexo VI, item X",
  "reducao_destino": "0"
}
```

`tratamento` é `reducao_base`, `isencao`, `nao_tributada` ou `diferimento`. `percentual` vale para redução e diferimento. `reducao_destino` é a redução que o destino aplica no DIFAL e na ST.

### Validações e erros

A biblioteca recusa a entrada antes de calcular:

- UF fora das 27 siglas, NCM sem 8 dígitos, origem fora de 0 a 8, valor ou desconto negativo, desconto maior que o valor.
- `pis_cofins`, `metodo_difal` ou `tratamento` com valor fora da lista.
- Benefício de convênio aplicado a NCM que não está na lista da regra.
- ST devida sem MVA conhecida, MVA informada para venda que não é de revenda, combustível ou cigarro com base por preço.
- NCM que não está na TIPI (quando não há `aliquota_ipi`).
- Ano sem alíquotas de IBS/CBS na biblioteca.

Na CLI, erro vai para stderr como `{"erro": "..."}` com código de saída 1.

### Saída

```json
{
  "itens": [
    {
      "ncm": "84713012",
      "valor_total": "1150.00",
      "tributos": {
        "IPI":   {"base": "1000.00", "aliquota": "15", "valor": "150.00", "cst": "50", "fundamento": "...", "extras": {}},
        "ICMS":  {"base": "1150.00", "aliquota": "12", "valor": "138.00", "cst": "00", "fundamento": "...", "extras": {}}
      }
    }
  ],
  "totais": {"IPI": "150.00", "ICMS": "138.00"},
  "valor_nota": "1150.00"
}
```

Todo valor vem como texto, para não perder casas no JSON. `extras` traz dados extra quando existem: `conferir` (ponto a verificar), `cbenef`, `valor_desonerado`, `valor_diferido`, `mva_aplicada`, `cclass_trib` e outros.

---

## Auditoria de NF-e

Lê um XML de NF-e (com ou sem `nfeProc`, com ou sem namespace), confere a conta do próprio XML e recalcula cada item pela legislação.

```python
from app.auditoria.auditoria import auditar

relatorio = auditar("35261011222333000181550010000000011000000010-nfe.xml")
relatorio.ok  # False
for a in relatorio.achados:
    print(a.tipo, a.item, a.campo, a.nota, a.esperado, a.detalhe)
```

```bash
python -m app nota.xml
python -m app nota.xml --regime real   # quando o CRT é 3 e o PIS não denuncia o regime
```

![Auditoria apontando alíquota interestadual errada e DIFAL esquecido](https://raw.githubusercontent.com/xhinzz/tributos-br/main/docs/img/auditoria.svg)

| Tipo | Significado | Exemplo |
|---|---|---|
| `conta` | O XML não fecha com ele mesmo | `vCBS` diferente de `vBC × pCBS` |
| `regra` | O recálculo dá outro valor | 18% numa venda de SP para o RJ (o correto é 12%); DIFAL devido e ausente |
| `aviso` | Pode estar certo, vale conferir | Alíquota interna menor que a modal (produto com alíquota própria) |

- `relatorio.ok` é `False` quando há `conta` ou `regra`.
- Tolerância de R$ 0,01 nas comparações de valor.
- Benefício, cBenef, MVA e alíquota interna própria vêm da nota. A auditoria só confere a conta deles.
- Notas de entrada, complementares e de devolução têm só a conta conferida.
- Código de saída da CLI: `0` sem achado de `conta` ou `regra`; `3` com achado. Serve para pipeline.

---

## Limites

O que a biblioteca **não** faz, para não passar uma confiança que ela não tem:

- **Benefícios estaduais.** Cada RICMS tem centenas de reduções, isenções e créditos presumidos que mudam com frequência. A base traz os convênios nacionais. O resto entra por `Beneficio(...)`.
- **MVA.** Cada UF fixa a sua, e não existe fonte oficial centralizada. `mva.csv` traz exemplos conferidos de SP. Nas demais, informe `mva` no item. Base por pauta, PMPF ou preço sugerido não é calculada.
- **Acordos de ST.** Os protocolos que listam produtos por NCM em vez de CEST (Prot. 104/09 e 84/11) não estão na tabela, e as exclusões de CEST do Prot. 196/09 também não. A ST interna de cada UF depende de `mva` ou de `mva.csv`.
- **Método do DIFAL.** AP, BA, MA, MS e SP não publicam fórmula nem exemplo para o não contribuinte. A tabela segue a letra da lei, e o resultado traz `extras["conferir"]`.
- **Valor desonerado.** Usa a fórmula simples (base cheia × alíquota − ICMS devido). Algumas UFs exigem outra (o RJ calcula por dentro).
- **Alíquota por produto.** Só SP, MG, PR e RJ, e só produtos que a norma identifica por NCM. Ficam de fora os produtos descritos só por texto, combustíveis (ICMS por litro) e os casos em que o NCM é bem mais amplo que a descrição. Nas demais UFs, informe `aliquota_icms`.
- **Monofásico.** O que o NCM não decide sai com `extras["conferir"]`: autopeça vendida a montadora, caminhão com redução pela carga útil, varejista de bebida fria que revende a zero (use `pis_cofins="aliquota_zero"`). Combustíveis (ad rem) não são tratados.
- **Fora do escopo:** serviços (ISS), Imposto Seletivo (2027), ST em uso e consumo, Zona Franca de Manaus, devolução e nota complementar.

O cálculo é ferramenta de apoio. Não substitui a validação do responsável fiscal da empresa.

---

## Dúvidas e erros

Dúvida de uso ou caso fiscal em que a biblioteca calcula diferente do seu ERP? Abra uma discussão em [Discussions → Q&A](https://github.com/xhinzz/tributos-br/discussions/categories/q-a), com a operação (UFs, regime, NCM, valores) e o que você esperava. Erro confirmado vira issue.

---

## Licença

[MIT](LICENSE). As tabelas reproduzem atos oficiais, que não são protegidos por direito autoral (Lei 9.610/1998, art. 8º, IV).
