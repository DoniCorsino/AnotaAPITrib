# Design

## Context

`app/tributos/ibs_cbs/receita.py` (`calcular_ibs_cbs`) envia a nota à calculadora escolhida por `roteamento.py`. Quando a calculadora responde com status diferente de 200, a função devolve `INCONSISTENCIA_ENTRADA` com `corpo.get("errors") or [corpo]`. A calculadora do Simples, em caso de recusa de tipo de documento, responde HTTP 422 com `errors` no nível da operação, por exemplo `{"code": "VSN-015", "pointer": "#/tpDoc", "detail": "..."}` (observado em teste com a stack real). A vigência do Simples está na whitelist `TIPO_DFE_CALCULO_SIMPLES_NACIONAL` da calculadora (`calculadora-rtc-regime-regular/flyway/sql/manutencao/V0050__parametrizacao_calculo_simples_nacional.sql` e `V0051__vinculo_atividades_cte_bpe_nfcom_simples_nacional.sql`), que a API não copia. Ver proposal.md, Why.

## Goals / Non-Goals

**Goals:**
- A API traduz a recusa de tipo de documento por vigência em `NAO_APLICAVEL`, usando a própria resposta da Receita.
- A API não fixa data de vigência do Simples no código.

**Non-Goals:**
- Não alterar o corte de 2026 do regime regular.
- Não alterar payload, leitura da resposta de cálculo ou tributos locais.
- Não tratar `pRedAliq`, `cClassTrib` ou VSN-022 (ver proposal.md, Impact).

## Decisions

**1. O mapeamento usa código, pointer e detail da própria resposta.**
Quando a rota é `simples-nacional`, a resposta não é 200 e algum erro tem `code` `VSN-015` com `pointer` `#/tpDoc`, a função devolve, por item, `{"estado": "NAO_APLICAVEL", "erros": [], "motivo": <detail do erro>}`. Os demais casos seguem o ramo atual.
Alternativa descartada: corte de data fixo em 2027 (`if rota.nome == "simples-nacional" and ano < 2027`). Mais simples, mas fica errado quando a Receita libera datas anteriores.

**2. O erro é tratado no ramo de status diferente de 200.**
A recusa observada vem em 422 no nível da operação. Não tratamos, nesta mudança, um VSN-015 que venha por item dentro de um 200; se isso aparecer, vira caso novo.

**3. Nenhuma constante nova.**
Não há `ANO_INICIO` para o Simples. `ANO_INICIO_IBS_CBS` continua só para o regime regular.

## Risks / Trade-offs

- **Dependência do código VSN-015:** se a Receita trocar o código ou o `pointer`, a recusa volta a aparecer como `INCONSISTENCIA_ENTRADA`. Mitigação: smoke test da stack real (tasks.md 3.1) e teste unitário com a resposta real (tasks.md 2.1).
- **Chamada desnecessária em 2026:** a API continua enviando a nota à calculadora, que recusa. Custo: uma chamada por nota. Aceito, porque é o que faz a API acompanhar a Receita.
- **Contrato:** consumidor que tratava `INCONSISTENCIA_ENTRADA` nesse caso passa a receber `NAO_APLICAVEL`. Ver proposal.md, Impact.
