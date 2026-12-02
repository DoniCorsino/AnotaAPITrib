# Design

## Context

Estado atual (ver proposal.md para a motivação): `app/` separa por camada (`controllers/`, `services/`, `models/`, `clients/`, `dados/`). Fluxo de `POST /v1/calcular`: `controllers/calculo.py` → `services/calculo.py` → `services/nota.py` → `services/tributos_legados.py` → `services/tributos/{ipi,icms,pis_cofins}.py` (lêem `models/tabelas.py` ← `app/dados/*.csv`) → `services/roteamento.py` → `services/ibs_cbs_receita.py` (usa `models/payloads.py` e `clients/http.py`) → `services/consolidacao.py`.

Acoplamentos observados que a divisão precisa respeitar:
- `icms.py` contém `calcular` (ICMS próprio), `_difal`, `_cruzar_difal` e `_substituicao` (ST). O DIFAL lê `dados_uf(...).difal_base`, coluna de `ufs.csv`; ICMS, DIFAL e auditoria leem essa mesma tabela de UF.
- `tabelas.dados_uf`, `aliquota_produto` e `regra` (benefícios) servem ao ICMS; `mva`, `acordo_st` e `conferir_cest` à ST; `aliquota_tipi` ao IPI; `monofasico` ao PIS/COFINS; `cclass_trib`, `sugerir_cclass_trib` e `no_anexo_lc214` ao IBS/CBS. A auditoria (`services/tributos/auditoria.py`) lê tabelas de ICMS, ST e DIFAL.
- As listas em `dados/listas/` são usadas por mais de um tributo (benefícios do ICMS, monofásico, cClassTrib).
- Restrições: a suíte em `tests/` prova que nada mudou; as calculadoras Java (`calculadora-rtc-*`) são só leitura; `bkp/` é só leitura.

## Goals / Non-Goals

**Goals:**
- Atualizar um tributo mexe em uma pasta só: conta, leitura de tabelas e CSVs juntos.
- Nenhum tributo importa de outro: todos importam só de `comum/`. Sem import circular por construção.
- Refactor verificável: um teste de respostas salvas, criado antes de mover código, prova a cada módulo que o JSON não mudou.
- Comportamento idêntico: mesmas rotas, mesmo JSON, mesmos testes passando.

**Non-Goals:**
- Mudar regra de cálculo, trocar FastAPI ou migrar dict para Pydantic.
- Apagar `bkp/` ou as pastas antigas do disco.
- Mexer na `auditoria` além de mudar de lugar e de imports.

## Decisions

1. **Estrutura alvo**

   ```
   app/
     main.py  __main__.py  config.py
     api/        rotas, erros, xml, exemplos, cli, resposta.py (JSON de saída)
     calculo/    calculo.py (ordem), nota.py, tributos_locais.py, ncm.py
     tributos/
       icms/       calculo.py  tabelas.py  dados/beneficios.csv
       difal/      calculo.py
       st/         calculo.py  tabelas.py  dados/{mva,st_acordos,cest}.csv
       ipi/        calculo.py  tabelas.py  dados/tipi.csv
       pis_cofins/ calculo.py  tabelas.py  dados/pis_cofins_monofasico.csv
       calculo.py  (roda IPI, ICMS com ST e DIFAL, PIS/COFINS na ordem)
       ibs_cbs/    regime.py  roteamento.py  receita.py  payloads.py
                   tabelas.py  dados/cclass_trib.csv
     auditoria/  conferência do XML
     danfse/     repasse do XML da NFS-e ao gerador de PDF
     comum/      leitor.py (leitor de CSV + vigência), ufs.py (dados_uf), aliquotas_produto.py,
                 icms_comum.py (alíquota interna, benefício aplicado, aviso), prefixos_ncm.py,
                 dominio.py, entrada.py, erros.py, municipio.py, cnpj.py, http.py,
                 dados/{ufs,aliquotas_produto}.csv, dados/listas/*.csv
   ```

   Alternativa: manter camadas e só criar o guia. Rejeitada: o usuário quer um módulo isolado por assunto para corrigir ou atualizar sem caçar em várias pastas.

2. **Núcleo `comum/`.** Recebe `_ler`/`_vigente` (hoje em `tabelas.py`), `models/dominio.py`, `entrada.py`, `erros.py`, `municipio.py`, `tributos/cnpj.py` e `clients/http.py`. Regra: `st/` e `difal/` importam só de `comum/`. `icms/calculo.py` chama `st/calculo.py` e `difal/calculo.py` (o ICMS próprio entra na conta dos dois), e `tributos/calculo.py` chama `ipi`, `icms` e `pis_cofins`; fora esses dois orquestradores, um tributo não importa de outro. Nome do leitor: `leitor.py`, porque `csv.py` esconderia o módulo `csv` da biblioteca padrão. O leitor ganha o pacote de dados como parâmetro (hoje fixo em `resources.files("app")/dados`), para cada tributo ler a própria pasta `dados/`.

3. **Tabela de UF compartilhada.** `ufs.csv` e `dados_uf`/`DadosUF` vão para `comum/ufs.py`, porque ICMS, DIFAL e auditoria os usam. Isso elimina a dependência `difal/` → `icms/` e o risco de import circular. Alterar alíquota interna de UF = editar `comum/dados/ufs.csv`.

   **Alíquota por produto e peças compartilhadas.** Na implementação apareceu o mesmo acoplamento: ST e DIFAL usam a alíquota interna do item (`aliquota_interna`, que lê `aliquotas_produto`), o benefício já aplicado (`Aplicado`) e o aviso "conferir" (`avisar`), antes privados do `icms.py`. Se ficassem no ICMS, `icms` importaria `st` e `st` importaria `icms`. Foram para `comum/` (`aliquotas_produto.py` com `dados/aliquotas_produto.csv`, e `icms_comum.py`). O helper de prefixo de NCM (`prefixos_ncm.cobre`) e a leitura das listas (`leitor.lista_ncms`) também são compartilhados.

   **Listas compartilhadas** (`conv52_*`, `lc214_anexo_*`, `lei10485_*`) ficam em `comum/dados/listas/`, porque mais de um tributo as usa. Mover para um tributo só criaria dependência cruzada.

4. **Divisão de `icms.py`** em `icms/calculo.py` (ICMS próprio, benefício, Simples), `difal/calculo.py` (`_difal`, `_cruzar_difal`) e `st/calculo.py` (`_substituicao`). `icms.calcular` continua o ponto de entrada e devolve o mesmo dict de tributos, chamando difal e st. A ordem IPI → ICMS → PIS/COFINS em `calculo/calculo.py` não muda.

5. **Divisão de `tabelas.py`** pelas funções listadas em Context (`dados_uf` vai para `comum/ufs.py`), cada grupo no `tabelas.py` do tributo dono, com os mesmos nomes de função e os mesmos tipos (`DadosUF`, `Regra`, `AcordoST`, `Monofasico`, `AliquotaProduto`, `ClassTrib`). Isso mantém o corpo das funções igual e deixa o diff dos testes só nos imports.

6. **`ibs_cbs/` concentra a Receita**: `regime.py` (`RegimeCalculadora`, antes `Regime` em `models/regime.py`, para não confundir com o `Regime` tributário de `dominio.py`), `roteamento.py`, `receita.py` (antes `services/ibs_cbs_receita.py`) e `payloads.py`. Mudou o formato da Receita: abrir `payloads.py`. Mudou a URL ou o regime: `roteamento.py` e `config.py`.

7. **`api/resposta.py`** (antes `services/consolidacao.py`) monta o JSON de saída, mantendo `juntar` e `estado_geral`. É a "view" do MVC. `controllers/*` viram `api/*`.

8. **`legado` → `locais`**: renomeação só de identificadores internos (módulo, funções, parâmetros, testes, docs). Antes, buscar `legado` nos asserts e em `docs/api-json.md`; chave do JSON público não se renomeia.

9. **Empacotamento dos CSVs.** Como os CSVs passam a morar em vários pacotes, `pyproject.toml` (package-data) e `docker/app.Dockerfile` precisam listar `app/**/dados/**/*.csv`; os `scripts/atualizar_*.py` escrevem nos caminhos novos.

10. **Rede de segurança.** Antes do primeiro movimento, `tests/respostas_salvas/` guarda as respostas de `/v1/calcular` (entrada e saída em JSON) de notas que cobrem SP→SP, SP→RJ, ST, DIFAL (todas as bases), Simples, MEI, exportação e erro da Receita (Receita simulada). O teste roda a lógica atual e exige igualdade exata; se uma resposta mudar de propósito no futuro, o arquivo é regravado e a diferença aparece no diff. Um segundo teste abre todos os CSVs de todos os módulos e falha se existir `.csv` fora das pastas `dados/` previstas. Alternativa: confiar só nos testes existentes; rejeitada porque não cobrem a resposta completa do endpoint.

11. **Testes por módulo**: `tests/tributos/<tributo>/` recebe os testes do módulo (`test_tabelas_uf` → `comum`, `test_tipi` → `ipi`, `test_monofasico` → `pis_cofins`, `test_aliquotas_produto`, `test_interestadual`, `test_regras` na parte de benefícios → `icms`, `test_st_acordos` → `st`, `test_difal_oficial` → `difal`, `test_reforma` → `ibs_cbs`, `test_cnpj` → `comum`, `test_auditoria` → `auditoria`). Testes que cruzam módulos (`test_calculo`, `test_readme`, `tests/api/`) ficam onde estão.

12. **Guia `docs/mapa-do-codigo.md`**: uma seção "quero atualizar X → abra Y" por tributo, com o caminho do CSV, da tabela e da conta; mais o diagrama do fluxo de `/v1/calcular`, a lista das variáveis (`config.py`, `comum/dominio.py`, `dados/`) e a regra "tributo não importa de tributo". Cada arquivo-chave ganha na docstring de topo "Camada/Módulo: ... Responde: ...", sem apagar comentários existentes.

## Risks / Trade-offs

- [Dividir `icms.py` muda o resultado] → o teste de respostas salvas (decisão 10) compara o JSON completo a cada módulo; funções são movidas sem editar o corpo; começar por `ipi` e `pis_cofins`. Resta o risco inerente de mexer em código que funciona, mas ele aparece na hora, não em produção.
- [CSV não encontrado depois de mover] → o teste de carga abre todos os CSVs e falha com CSV fora do lugar; `pyproject.toml` e `Dockerfile` conferidos com `import app.main` e o build da imagem.
- [Import circular] → eliminado por construção: tributos importam só de `comum/`; `ufs.csv` mora em `comum/`.
- [Renomear `legado` atinge chave pública] → tarefa 1.2 lista as ocorrências antes; só identificadores internos; o teste de respostas salvas confirma.
- [Diff grande] → branch própria e um commit por grupo de tarefas, com a suíte verde ao fim de cada grupo; um grupo com problema se desfaz sozinho.
- [Mudanças pendentes da unificação no git] → commitar a unificação antes de começar; a branch desta mudança parte de um estado limpo.
