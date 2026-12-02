# Spec Delta

## Purpose

Define como a API trata a resposta da calculadora de IBS/CBS do Simples Nacional quando ela não calcula o documento por vigência, para que o cliente não confunda a recusa da calculadora com erro de entrada e para que a API acompanhe a Receita sem depender de data fixa.

## ADDED Requirements

### Requirement: Recusa de tipo de documento por vigência vira não aplicável
Para emitente do Simples Nacional, quando a calculadora do Simples Nacional da Receita recusa a nota com o erro VSN-015 no campo `tpDoc`, o sistema SHALL devolver, em cada item, `estado` igual a `NAO_APLICAVEL` com `motivo` igual ao texto de `detail` devolvido pela calculadora, e SHALL devolver `erros` vazio nesses itens.

#### Scenario: Nota do Simples recusada por VSN-015 em 2026
- **WHEN** o emitente é do Simples Nacional, a data da nota é 23/10/2026, com dois itens, e a calculadora responde com VSN-015 no pointer `#/tpDoc`
- **THEN** cada item devolve `estado` `NAO_APLICAVEL`, `motivo` com o `detail` da calculadora e `erros` vazio

#### Scenario: Totais de IBS/CBS na recusa por VSN-015
- **WHEN** a nota do Simples é recusada por VSN-015
- **THEN** os totais de IBS e CBS vêm `null` e o `estado_ibs_cbs` da nota é `NAO_APLICAVEL`

### Requirement: Outros erros da calculadora do Simples continuam como erro de entrada
Quando a calculadora do Simples Nacional recusa a nota com erro diferente de VSN-015 no `tpDoc`, o sistema SHALL manter o comportamento atual: `estado` `INCONSISTENCIA_ENTRADA` com os `erros` devolvidos pela calculadora.

#### Scenario: Erro de item na calculadora do Simples
- **WHEN** a calculadora do Simples responde com VSN-022 no `cClassTrib`
- **THEN** os itens devolvem `estado` `INCONSISTENCIA_ENTRADA` com o erro VSN-022 em `erros`

### Requirement: Simples Nacional que a calculadora aceita é calculado
Para emitente do Simples Nacional cujo documento a calculadora aceita e calcula, o sistema SHALL devolver o IBS/CBS que a calculadora calcular, sem depender da data da nota.

#### Scenario: Nota do Simples aceita pela calculadora em 2027
- **WHEN** o emitente é do Simples Nacional, a data é 15/03/2027 e o item tem base 150,00 com alíquotas 0,10% (IBS) e 0,90% (CBS)
- **THEN** o item devolve `estado` `CALCULADO`, IBS 0,15 e CBS 1,35

### Requirement: Regime regular não muda
Para emitente de regime `real` ou `presumido`, o sistema SHALL manter o comportamento atual de IBS/CBS, incluindo o corte de 2026 do regime regular.

#### Scenario: Regime regular em 2026
- **WHEN** o emitente é de regime `real` e a data da nota é 23/10/2026
- **THEN** a nota é enviada à calculadora do regime regular, como hoje
