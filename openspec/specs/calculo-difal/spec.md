# calculo-difal Specification

## Purpose

Define como a biblioteca calcula base e valor do DIFAL em venda interestadual a não contribuinte, para que o resultado bata com a NF-e emitida e seja reproduzível por qualquer conta do relatório.

## Requirements

### Requirement: Base por dentro do DIFAL em PR
Para destino PR com data de emissão a partir de 07/01/2025, o sistema SHALL calcular `base = valor ÷ (1 − alíquota interna)` e `DIFAL = base × (alíquota interna − alíquota interestadual)`, sem descontar o ICMS de origem uma segunda vez.

#### Scenario: Item 1 da nota SP→PR
- **WHEN** o item vale 1778,10, a interestadual é 12% e a interna de PR é 19,5%
- **THEN** a base do DIFAL é 2208,82 e o valor do DIFAL é 165,66

#### Scenario: Demais itens da nota
- **WHEN** os itens valem 1422,48, 2667,15, 2951,50 e 1693,20
- **THEN** base e DIFAL são, em ordem, 1767,06/132,53, 3313,23/248,49, 3666,46/274,98 e 2103,35/157,75, com tolerância de 0,01

#### Scenario: PR antes de 07/01/2025
- **WHEN** a emissão é em ou antes de 06/01/2025
- **THEN** o método anterior (base única, valor × 7,5% com 12% de origem) continua valendo

### Requirement: Arredondamento único
O sistema SHALL manter precisão cheia em todo o cálculo do DIFAL e arredondar uma só vez, por campo, no final.

#### Scenario: Base e valor arredondados de forma independente
- **WHEN** a base cheia é 2208,8198… e o DIFAL cheio é 165,6614…
- **THEN** a base sai 2208,82 e o valor sai 165,66, ambos derivados do número não arredondado

### Requirement: Cruzamento interno do DIFAL
O sistema SHALL recalcular o DIFAL por `(valor − ICMS origem) ÷ (1 − interna) × interna − ICMS origem` e MUST sinalizar erro se a diferença para o resultado principal passar de R$ 0,01.

#### Scenario: As duas formas coincidem
- **WHEN** valor 1778,10, ICMS de origem 213,37, interna 19,5%
- **THEN** as duas formas dão 165,66 e nenhum erro é sinalizado

#### Scenario: Formas divergem
- **WHEN** a diferença entre as duas formas passa de 0,01
- **THEN** o cálculo falha com erro explícito em vez de devolver valor

### Requirement: Conta do DIFAL a partir do cálculo
O resultado do DIFAL SHALL expor os números usados no cálculo (base, alíquotas, ICMS de origem e valor), e qualquer texto de "conta" mostrado ao usuário MUST ser montado desses mesmos números.

#### Scenario: Texto da conta de PR
- **WHEN** o DIFAL de PR do item 1 é exibido
- **THEN** a conta mostra `2208.82 × (19.5% − 12%) = 165.66`, nunca `1943.76 × 19.5% = 145.78`

### Requirement: FCP e redução de base do destino
O DIFAL SHALL somar o FCP do destino à alíquota interna usada na base quando houver, e aplicar a redução de base do destino quando o benefício a prever; UFs sem esses casos conferidos MUST continuar avisando "conferir".

#### Scenario: PR sem FCP
- **WHEN** o destino é PR e o FCP cadastrado é 0
- **THEN** não há `FCP_DIFAL` no resultado
