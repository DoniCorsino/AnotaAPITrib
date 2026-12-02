# auditoria-nfe-ibs-cbs-base Specification

## Purpose

Define como a auditoria de NF-e trata a base de cálculo do IBS/CBS informada no XML, sem cobrar uma regra de validação que a NT oficial já removeu.

## Requirements

### Requirement: Base do IBS/CBS não reprova a nota
A auditoria MUST NOT anotar erro (`conta` ou `regra`) por `gIBSCBS/vBC` diferir da soma que a regra UB16-10 descrevia, porque a NT 2026.008 removeu essa regra.

#### Scenario: Base diferente da soma antiga
- **WHEN** um item traz `vBC` do IBS/CBS 2582,50 e a soma da antiga UB16-10 dá 3234,10
- **THEN** a auditoria não anota erro e o relatório continua `ok` se não houver outro erro

### Requirement: Aviso pela LC 214
Quando `gIBSCBS/vBC` diferir da soma `vProd + vFrete + vSeg + vOutro − vDesc − vPIS − vCOFINS − vICMS − vFCP − vICMSUFDest − vFCPUFDest` por mais de R$ 0,01, a auditoria SHALL emitir um `aviso` que cite a LC 214, art. 12, §2º, como fonte a conferir.

#### Scenario: Base fora da soma
- **WHEN** o item traz `vBC` 744,15 e a soma dá 743,15
- **THEN** a auditoria emite aviso de `vBC (IBS/CBS)` com esperado 743,15, sem anotar erro

#### Scenario: Base dentro da tolerância
- **WHEN** a diferença é de até R$ 0,01
- **THEN** não há aviso

### Requirement: Alíquota e valor do IBS/CBS continuam conferidos
A auditoria SHALL continuar conferindo `vIBSUF`, `vIBSMun` e `vCBS` contra `vBC × alíquota`, usando o `vBC` informado, como erro (`conta`).

#### Scenario: CBS fora da conta
- **WHEN** `vBC` é 744,15, `pCBS` é 0,9 e `vCBS` é 7,00
- **THEN** a auditoria anota erro de `vCBS` com esperado 6,70

### Requirement: CST 60 no recálculo da auditoria
A auditoria SHALL passar ao recálculo que o item com CST 60 tem ICMS já retido anteriormente, para que o recálculo não acuse ICMS próprio nem deduza esse ICMS da base.

#### Scenario: Item 4 com CST 60
- **WHEN** o XML traz `ICMS60` com `vICMSSubstituto` 651,60 e nenhum `vICMS`
- **THEN** o recálculo do item tem ICMS com valor 0 e CST 60, e a auditoria não anota achado de ICMS
