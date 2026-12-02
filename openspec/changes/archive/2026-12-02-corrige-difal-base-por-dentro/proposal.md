# Proposal

## Why

Para SP→PR (12% interestadual, 19,5% interna), a API devolve base e DIFAL que não batem com a NF-e emitida: no item 1 (R$ 1.778,10) o DIFAL esperado é 165,66 e `vBCUFDest` esperado é 2.208,82. Hoje o `ufs.csv` committed marca PR como `por_dentro`, que dá 145,78 (`1943,76 × 7,5%`, desconta o ICMS de origem duas vezes). A cópia de trabalho já troca PR para `dupla`, o que acerta o valor (165,66), mas ainda devolve `vBCUFDest = 1943,76`. O relatório de 01/12/2026 pede base única por dentro: `vBCUFDest = valor ÷ (1 − interna)`.

Além disso, o comparador do XML trata a API como verdade e não valida o grupo `ICMSUFDest` pelas regras do próprio XML. O resultado: os 18 erros do XML (`vBCUFDest` com valor do DIFAL por fora) ficam misturados a 15 divergências de centavos que são falso positivo.

## What Changes

- DIFAL de PR (desde 07/01/2025): `vBCUFDest = valor ÷ (1 − alíq. interna)` e `vICMSUFDest = vBCUFDest × (interna − inter)`. Item 1: base 2.208,82, DIFAL 165,66.
- Arredondar uma só vez, por campo, no final; sem arredondamentos intermediários que alterem o centavo.
- Cruzamento interno: recalcular pelo ICMS de origem (`(valor − ICMS origem) ÷ (1 − interna) × interna − ICMS origem`) e acusar bug se divergir mais de R$ 0,01 da fórmula principal.
- Texto da "conta" do DIFAL montado a partir dos mesmos números do cálculo (hoje o `teste_front` monta a string por conta própria e pode mostrar aritmética falsa).
- Auditoria do XML: regras independentes da API para cada item com `ICMSUFDest` (base por dentro, consistência do grupo, valor do DIFAL, total da nota), todas com tolerância de R$ 0,01.
- Comparação com tolerância de R$ 0,01 em ICMS, PIS e COFINS (já existe `TOLERANCIA`; conferir que todos os caminhos a usam).
- Testes de ouro com os 5 valores distintos da nota e teste de propriedade (fórmula A = fórmula B).
- Fora de escopo: FCP e redução de base em outras UFs (só cobrir antes de liberá-las), NFC-e, NFS-e, devolução, emissão/reemissão do XML no ERP, conferência no Portal SVRS e homologação SEFAZ (tarefas manuais registradas, não de código), alteração das calculadoras Java.

## Capabilities

### New Capabilities
- `calculo-difal`: base e valor do DIFAL (e FCP-DIFAL) por UF de destino e vigência, método de base, string da conta e cruzamento interno.
- `auditoria-nfe-difal`: validação do grupo `ICMSUFDest` do XML por regras próprias, tolerância de R$ 0,01 e separação entre erro real do XML e divergência de centavos.

### Modified Capabilities

(nenhuma: `openspec/specs/` ainda está vazio)

## Impact

- `tributos-br/tributos_br/icms.py` (`_difal`), `tributos-br/tributos_br/dados/ufs.csv` (método de PR), `tributos-br/tributos_br/auditoria.py` (comparação do DIFAL e novas regras).
- `tributos-br/tests/test_difal_oficial.py`, `test_calculo.py`, `test_auditoria.py`: o caso `("PR", …, 1093.17, 93.17)` muda para base 1242,24.
- `service/payloads.py` consome `DIFAL`; conferir que `vBCUFDest`/gComponentesBC não dependem da base antiga.
- `tributos-br/teste_front/index.html`: montar a conta a partir de `base`, `aliquota`, `valor` e `extras` vindos da API.
- A cópia `service-doni/` é untracked e não entra neste change.
- O working tree já tem mudanças não commitadas em `icms.py`, `ufs.csv`, `auditoria.py` e testes: o apply parte delas.
