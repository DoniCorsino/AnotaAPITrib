# Proposal

## Why

Nota de 2026 com emitente no Simples Nacional é enviada à calculadora da Receita do Simples, que hoje não aceita o tipo de documento nesse ano (whitelist `TIPO_DFE_CALCULO_SIMPLES_NACIONAL`, vigência a partir de 2027-01-01). A Receita recusa com VSN-015 (`pointer` `#/tpDoc`), e a API devolve `INCONSISTENCIA_ENTRADA`, o que sugere erro no input do cliente. O erro é de vigência da calculadora, não de entrada. A API não deve fixar essa data no próprio código: a Receita pode liberar datas anteriores, e a API tem de acompanhar a resposta dela.

## What Changes

- Quando a calculadora do Simples Nacional recusa a nota com VSN-015 no `tpDoc`, a API devolve, em cada item, `estado: "NAO_APLICAVEL"` com `motivo` igual ao `detail` que a Receita devolveu. Não há data fixa no código.
- Outros erros da calculadora do Simples continuam como `INCONSISTENCIA_ENTRADA`.
- Quando a calculadora calcula (hoje a partir de 2027; amanhã, qualquer data que ela aceite), a API segue como hoje, sem mudança de código.
- Regime regular não muda.
- Os tributos locais não mudam.

## Capabilities

### New Capabilities
- `ibs-cbs-simples-nacional`: como a API trata a resposta da calculadora de IBS/CBS do Simples Nacional, em especial quando ela recusa o tipo de documento por vigência.

### Modified Capabilities
<!-- Nenhuma: openspec/specs/ não tem capability de IBS/CBS. -->

## Impact

- Código: `app/tributos/ibs_cbs/receita.py`, no ramo em que a calculadora responde com status diferente de 200 (hoje `corpo.get("errors") or [corpo]`).
- Contrato de resposta: em nota Simples recusada por VSN-015, `estado` passa de `INCONSISTENCIA_ENTRADA` para `NAO_APLICAVEL`. Consumidores que tratavam esse caso como erro de entrada precisam ser avisados.
- Dependência: o mapeamento depende do código `VSN-015` e do `pointer` `#/tpDoc` da calculadora. Se a Receita mudar esses valores, a nota volta a aparecer como erro de entrada até o mapeamento ser atualizado.
- Testes: `tests/respostas_salvas` usa Receita simulada e não cobre esse caso real; é preciso teste unitário com a resposta 422 real e smoke test com a stack.
- Fora do escopo: redução de alíquota (`pRedAliq`/`gRed`), validação de `cClassTrib` contra o tipo de documento (VSN-022), linha de IBS/CBS no `.md` do comparador de `scripts/teste_front/index.html`, e a reorganização de arquivos de `padroniza-estrutura-arquivos`.
