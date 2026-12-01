# Design

## Context

Estado observado em `tributos-br`:
- `auditoria.py::conta_base_ibs_cbs` (linhas 236–256) soma `vProd + vFrete + vSeg + vOutro − vDesc − vPIS − vCOFINS − vICMS − vFCP − vICMSUFDest − vFCPUFDest` e anota `conta` com detalhe "NT 2025.002, UB16-10" se `vBC` divergir mais de `TOLERANCIA`; é chamada em `contas()` (linha 168). O docstring do módulo (linha 3) cita essa base como exemplo de `conta`.
- `test_auditoria.py:107` exige `("vBC (IBS/CBS)", 1) == (744.15, 743.15)` entre os achados `conta`.
- `ibs_cbs.py:15` tem o comentário "LC 214, art. 12, §2º, V; NT 2025.002, UB16-10" sobre `DEDUZIDOS`; a base é `valor_operacao − sum(tributos[n].valor for n in DEDUZIDOS)` (linha 48).
- NT 2026.008 v1.00 (lida em PDF): histórico "Regras de validação removidas: UB16-10"; texto da regra termina em "Regra removida".
- `Item` (`modelos.py`) não tem como dizer que o ICMS foi retido antes. `icms.calcular` sempre usa `_proprio` e devolve CST 00 e 651,60 para o item 4 (3620 × 18%). `pis_cofins.calcular` usa `base = valor_operacao − valor_icms` (linha 47), então o ICMS calculado entra como exclusão também no PIS/COFINS.
- A auditoria monta `Item` a partir do XML em `_Auditoria.item()` (linhas ~295–312) e já ignora os campos de ICMS próprio para CST 60 (variável `retido`, linha ~327).
- O `teste_front` envia a `mva_ajustada` do XML ao JSON (linhas 323, 498, 644 de `index.html`); o mesmo caminho serve para um campo novo. O `service` repassa o item à biblioteca como dicionário; falta confirmar que um campo novo passa sem mudança.
- No XML de teste, PIS e COFINS do item 4 usam base 2968,40 (= 3620 − 651,60), isto é, também excluem o ICMS que o CST 60 não destaca.

## Goals / Non-Goals

**Goals:**
- Nota não reprova por regra que a NT removeu; o desvio da base do IBS/CBS continua visível como aviso.
- O cálculo trata CST 60: sem ICMS próprio, e sem esse ICMS deduzido das bases.

**Non-Goals:**
- DIFAL e ST de itens CST 60 (valor de `vICMSSTRet`), regras da LC 214 além de ICMS/PIS/COFINS na base, `service/` (salvo conferência), calculadoras Java, `ufs.csv`, o XML do ERP.

## Decisions

1. **Auditoria rebaixa a base do IBS/CBS a `aviso`.** Mantém a soma e a tolerância; muda o tipo e o detalhe para "LC 214, art. 12, §2º: conferir a base". `Relatorio.ok` só considera `conta` e `regra`, então o aviso não reprova. O detalhe não cita NT nem UB16-10 como vigente. A base correta não é afirmada, porque o art. 12 da LC 214 não foi lido.
2. **Campo `Item.icms_retido: bool = False`.** Mesma forma de `mva_ajustada`. Alternativa: inferir pelo CST num campo `cst_icms` — rejeitada, porque o cálculo não recebe CST de entrada e um booleano cobre só o caso pedido.
3. **`icms.calcular` com `icms_retido`:** para emitente de regime normal, devolve `Tributo(ZERO, ZERO, ZERO, "60", fundamento)`, sem FCP e sem ST própria calculada; `icms_cheio` não é usado como origem. Para Simples, ignora a marcação.
4. **PIS/COFINS:** `valor_icms` chega zero, então `base = valor_operacao`. A regra é a decisão do usuário: sem exclusão de ICMS com CST 60. Item 4: PIS 83,98, COFINS 386,62 (arredondamento atual de `centavos`).
5. **Base do IBS/CBS:** sem mudança em `ibs_cbs.py`; como o ICMS vale 0, a dedução some sozinha. Item 4: 3620,00 − 83,98 − 386,62 = 3149,40. Só o comentário da linha 15 muda.
6. **Auditoria passa `icms_retido=True`** em `item()` quando o CST de ICMS do XML é 60 (e o regime não é Simples), reaproveitando a detecção `retido`.
7. **`teste_front`:** novo campo de item `icms_retido`, preenchido a partir do CST 60 do XML, convertido a booleano como `mva_ajustada`.

## Risks / Trade-offs

- [O valor esperado do usuário para a base do IBS/CBS no item 4 é 3.234,10; a decisão dá 3.149,40] → registrado no proposal e na spec; 3.234,10 só sai se PIS/COFINS ficarem como no XML (68,87 e 317,03), o que a decisão rejeita.
- [O XML atual do item 4 diverge da API em PIS, COFINS e na base do IBS/CBS] → esperado e só do XML atual (exclui um ICMS não destacado); regenerado com PIS 83,98, COFINS 386,62, CBS 28,34 e IBS_UF 3,15, XML e API batem e o aviso não dispara.
- [Marcar `icms_retido` por engano zera o ICMS próprio] → só a auditoria e o front marcam, a partir do CST 60 do XML.
- [Aviso de base do IBS/CBS não reprova a nota] → fica visível no relatório e no front.

## Migration Plan

Sem migração. O campo novo tem padrão falso, então chamadas atuais não mudam. Rollback: remover o campo e voltar o tipo do achado para `conta`.

## Open Questions

- Em item CST 60, o DIFAL e o `vICMSSTRet` ficam como hoje (fora desta change). Revisar quando houver caso real.
