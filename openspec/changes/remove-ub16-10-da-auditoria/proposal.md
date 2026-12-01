# Proposal

## Why

Dois problemas aparecem no item 4 de `nfe_teste_complexa (3).xml` (refrigerante, CST 60, valor 3620,00):

1. A auditoria acusa como erro (`conta`) a base do IBS/CBS (`gIBSCBS/vBC`) fora da regra UB16-10 da NT 2025.002. A NT 2026.008 v1.00 removeu a UB16-10 (homologação 05/10/2026, produção 03/11/2026; o texto da regra termina em "Regra removida"). A regra foi removida e o valor esperado de 3234,10 também estava errado, porque usava o PIS/COFINS do XML, que exclui um ICMS não destacado. O valor do XML (2582,50) está mesmo errado; o que não vale é a fonte do achado. Esse achado, hoje o único do arquivo, faz `ok` sair falso.
2. A API calcula o item como CST 00: ICMS próprio de 651,60, que entra como dedução da base do IBS/CBS e do PIS/COFINS. Com CST 60 (ICMS e ST já recolhidos antes) a nota não destaca ICMS próprio, então esse valor não pode ser deduzido. O XML também deduz esse ICMS (vBC do IBS/CBS 2582,50), o que é erro do XML e só some quando o ERP regenerar a nota.

## What Changes

- Auditoria: a base do IBS/CBS deixa de gerar erro pela UB16-10. No lugar, emite `aviso` quando a base fugir da conta pela LC 214, art. 12, §2º, citando-a como fonte a conferir.
- Cálculo: novo campo `icms_retido` no item (ICMS próprio e ST já recolhidos anteriormente, CST 60). Com ele, o ICMS do item sai com valor 0 e CST 60, sem FCP, e esse ICMS deixa de ser deduzido da base do IBS/CBS e do PIS/COFINS.
- Auditoria: o item do XML com CST 60 passa `icms_retido` ao recálculo, para a API e a auditoria concordarem.
- `teste_front`: marca `icms_retido` quando o XML traz CST 60, como já faz com `mva_ajustada`.
- Decisão registrada: com CST 60, PIS/COFINS ficam sem exclusão de ICMS (base = valor da operação). No item 4, PIS 83,98, COFINS 386,62, base do IBS/CBS 3149,40, IBS_UF 3,15 e CBS 28,34. Isso não reproduz os 3.234,10 do relatório do usuário, que usa o PIS/COFINS do XML (68,87 e 317,03). Com o item 4 regenerado com esses valores, XML e API batem e o aviso não dispara.
- Referências à NT 2025.002, UB16-10 deixam de ser apresentadas como regra vigente (docstring, detalhe do achado, comentário em `ibs_cbs.py`).
- Fora de escopo: DIFAL com CST 60, ST de itens CST 60 (valor de `vICMSSTRet`), `vBC` de IBS/CBS por outras regras da LC 214, calculadoras Java, `ufs.csv`, correção do XML no ERP.

## Capabilities

### New Capabilities
- `auditoria-nfe-ibs-cbs-base`: como a auditoria trata a base do IBS/CBS do XML (sem rejeição própria da NT; aviso pela LC 214).
- `calculo-icms-retido-st`: tratamento do item com ICMS já retido anteriormente (CST 60) no cálculo de ICMS, PIS/COFINS e base do IBS/CBS.

### Modified Capabilities

(nenhuma: `openspec/specs/` ainda não tem specs; a change `corrige-difal-base-por-dentro` ainda não foi arquivada)

## Impact

- `tributos-br/tributos_br/modelos.py` (campo `icms_retido` em `Item`), `icms.py` (ICMS com CST 60), `auditoria.py` (`conta_base_ibs_cbs`, docstring, `item()`), `ibs_cbs.py` (comentário da linha 15), `tests/` de cálculo e de auditoria.
- `tributos-br/teste_front/index.html`: envio de `icms_retido`.
- `service/`: o item chega à biblioteca como dicionário; conferir se o campo novo passa sem mudança.
- Comportamento externo: item com `icms_retido` devolve ICMS zero (CST 60) e bases de PIS/COFINS e IBS/CBS maiores. O XML atual do item 4 diverge da API em PIS, COFINS e na base do IBS/CBS (aviso); a divergência é do XML atual e some quando o item for regenerado com PIS 83,98, COFINS 386,62, CBS 28,34 e IBS_UF 3,15.
- O nome da change ficou ligado ao primeiro escopo (UB16-10); o escopo agora inclui o CST 60.
