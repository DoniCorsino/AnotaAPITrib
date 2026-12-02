# Tasks

## 1. Mapeamento da recusa VSN-015

- [x] 1.1 Em `app/tributos/ibs_cbs/receita.py`, no ramo de status diferente de 200, para a rota `simples-nacional`: se houver erro com `code` `VSN-015` e `pointer` `#/tpDoc`, devolver por item `estado` `NAO_APLICAVEL`, `erros` vazio e `motivo` igual ao `detail` da calculadora
- [x] 1.2 Manter o ramo atual para os demais erros (`INCONSISTENCIA_ENTRADA` com `erros` da calculadora) e para o regime regular

## 2. Testes

- [x] 2.1 Teste: `clientes.post` simulado devolve 422 com VSN-015 em `#/tpDoc` para nota Simples; cada item vem `NAO_APLICAVEL` com o `detail` como `motivo` e `erros` vazio
- [x] 2.2 Teste: `clientes.post` simulado devolve 422 com VSN-022 para nota Simples; itens vêm `INCONSISTENCIA_ENTRADA` com o erro VSN-022
- [x] 2.3 Teste: nota Simples aceita pela calculadora (200 com `CALCULADO`) segue devolvendo o IBS/CBS calculado, sem depender da data
- [x] 2.4 Teste: nota de regime `real` em 2026 segue chamando a calculadora do regime regular
- [x] 2.5 Rodar `tests/respostas_salvas`; se um golden do Simples mudar, conferir que a diferença é só a recusa e só regravar com `REGRAVAR=1` depois de revisar

## 3. Verificação com a calculadora real

- [x] 3.1 Subir a stack com `docker compose up --build` e enviar a nota do Simples com data de 2026 a `http://localhost:9000/v1/calcular`; conferir `NAO_APLICAVEL`, `motivo` com o texto da Receita e totais `null`
- [x] 3.2 Enviar a mesma nota com data de 2027 e conferir o cálculo (IBS 0,15 e CBS 1,35 para base 150,00, alíquotas 0,10% e 0,90%)

## 4. Documentação

- [x] 4.1 Procurar em `docs/` e `README.md` a descrição de `INCONSISTENCIA_ENTRADA` ou de IBS/CBS no Simples e atualizar só o que ficar errado com a mudança
