# Tasks

## 1. Linha de base

- [x] 1.0 Confirmar com o usuário que a unificação em `app/` está commitada, criar a branch `organiza-codigo-mvc` e verificar que `git status` está limpo
- [x] 1.1 Rodar `python -m pytest tests -q` e anotar a contagem de testes passando; verificar que o número está registrado para comparar no fim de cada grupo
- [x] 1.2 Buscar `legado` em `docs/api-json.md` e nos asserts de `tests/` e listar as ocorrências que são chave do JSON público; verificar que a lista existe antes do grupo 9
- [x] 1.3 Listar quem importa cada função de `app/models/tabelas.py` (`grep`) e quem lê cada CSV de `app/dados/`; verificar que cada função e cada CSV tem um tributo dono, incluindo `listas/*.csv`

- [x] 1.4 Criar `tests/respostas_salvas/` com entrada e saída JSON de notas cobrindo SP→SP, SP→RJ, ST, DIFAL (cada base), Simples, MEI, exportação e erro da Receita (Receita simulada), mais o teste que compara a resposta atual com a salva; verificar que o teste passa antes de qualquer movimento
- [x] 1.5 Criar `tests/test_csvs.py` que abre todos os CSVs de `app/` pelo leitor e falha se existir `.csv` fora das pastas previstas; verificar que passa no estado atual

## 2. Núcleo `comum/`

- [x] 2.1 Criar `app/comum/` e mover `models/dominio.py`, `models/entrada.py`, `models/erros.py`, `models/municipio.py`, `services/tributos/cnpj.py` e `clients/http.py`; atualizar os imports; verificar que `python -m pytest tests -q` passa com a contagem da linha de base
- [x] 2.2 Criar `comum/csv.py` com `_ler` e `_vigente` (hoje em `tabelas.py`), recebendo o pacote de dados como parâmetro, e mover `app/dados/listas/` para `app/comum/dados/listas/`; verificar com um teste de carga que `listas/lc214_anexo_1.csv` abre e que `pytest` passa
- [x] 2.3 Mover `ufs.csv` para `app/comum/dados/` e `dados_uf`/`DadosUF` para `comum/ufs.py`; atualizar quem importa (`icms`, auditoria, testes) e mover `test_tabelas_uf.py` para `tests/comum/`; verificar que `test_tabelas_uf`, as respostas salvas e `pytest` passam
- [x] 2.4 Ajustar `pyproject.toml` e `docker/app.Dockerfile` para incluir `app/**/dados/**/*.csv`; verificar que `pip install .` (ou o build da imagem) inclui os CSVs de `comum/dados/listas/`

## 3. Módulo `ipi`

- [x] 3.1 Criar `tributos/ipi/` com `calculo.py` (de `services/tributos/ipi.py`), `tabelas.py` (`aliquota_tipi` e seus auxiliares) e `dados/tipi.csv`; mover `tests/regras/test_tipi.py` para `tests/tributos/ipi/`; verificar que o teste passa e que `scripts/atualizar_tipi.py` grava no CSV novo

## 4. Módulo `pis_cofins`

- [x] 4.1 Criar `tributos/pis_cofins/` com `calculo.py`, `tabelas.py` (`monofasico`, `_casa_monofasico`, `_ex_da_lista`) e `dados/pis_cofins_monofasico.csv`; mover `test_monofasico.py` para `tests/tributos/pis_cofins/`; verificar que `pytest` passa e que `scripts/atualizar_monofasicos.py` grava no CSV novo

## 5. Módulo `icms`

- [x] 5.1 Criar `tributos/icms/tabelas.py` com `aliquota_produto`, `AliquotaProduto`, `regra`, `Regra` e auxiliares, e mover `aliquotas_produto.csv` e `beneficios.csv` para `tributos/icms/dados/`; verificar que os testes `test_aliquotas_produto` e `test_regras` (movidos para `tests/tributos/icms/`) passam
- [x] 5.2 Mover `services/tributos/icms.py` para `tributos/icms/calculo.py` ainda inteiro (com DIFAL e ST dentro) e mover `test_interestadual.py`; verificar que `pytest` passa com a contagem da linha de base

## 6. Módulos `st` e `difal`

- [x] 6.1 Criar `tributos/st/` com `tabelas.py` (`mva`, `acordo_st`, `conferir_cest`, `AcordoST`) e `dados/{mva,st_acordos,cest}.csv`; mover `test_st_acordos.py` para `tests/tributos/st/`; verificar que o teste passa e que `scripts/atualizar_convenios.py` grava nos CSVs novos
- [x] 6.2 Extrair `_substituicao` de `icms/calculo.py` para `tributos/st/calculo.py` sem editar o corpo; verificar que os testes de ST e `pytest` passam com a contagem da linha de base
- [x] 6.3 Extrair `_difal` e `_cruzar_difal` para `tributos/difal/calculo.py`, importando só de `comum/` (nunca de `icms/`), e mover `test_difal_oficial.py` para `tests/tributos/difal/`; verificar que `pytest` passa e que não há import circular (`python -c "import app.main"`)

## 7. Módulo `ibs_cbs`

- [x] 7.1 Criar `tributos/ibs_cbs/` com `tabelas.py` (`cclass_trib`, `sugerir_cclass_trib`, `no_anexo_lc214`, `ClassTrib`) e `dados/cclass_trib.csv`; mover `test_reforma.py` para `tests/tributos/ibs_cbs/`; verificar que o teste passa e que `scripts/atualizar_reforma.py` grava no CSV novo
- [x] 7.2 Mover `models/regime.py` (enum renomeado para `RegimeCalculadora`), `services/roteamento.py`, `services/ibs_cbs_receita.py` (como `receita.py`) e `models/payloads.py` para `tributos/ibs_cbs/`; atualizar `services/calculo.py`, `nota.py` e testes de `tests/api/`; verificar que `pytest` passa e que a busca por `models.payloads`, `models.regime` e `ibs_cbs_receita` não acha nada em `app/` e `tests/`
- [x] 7.3 Apagar `models/tabelas.py` (já vazio de funções) e confirmar que nada o importa; verificar que a busca por `models.tabelas` e `models import tabelas` retorna vazio

## 8. Auditoria e `api/`

- [x] 8.1 Mover `services/auditoria.py` e `services/tributos/auditoria.py` para `app/auditoria/` e `test_auditoria.py` para `tests/auditoria/`; apontar para as `tabelas.py` novas; verificar que `pytest` passa
- [x] 8.2 Mover `controllers/*` para `app/api/` e `models/exemplos.py` para `api/exemplos.py`; verificar que `GET /openapi.json` (via `TestClient`) mostra os exemplos e `python -m app` sobe
- [x] 8.3 Mover `services/consolidacao.py` para `api/resposta.py`; verificar que a busca por `consolidacao` não acha nada em `app/` e `tests/` e que `pytest` passa

## 9. Cálculo, nomes e limpeza

- [x] 9.1 Mover `services/calculo.py`, `nota.py`, `ncm.py` e `tributos_legados.py` para `app/calculo/` (o último como `tributos_locais.py`, com `calcular_legado` → `calcular_locais`, `para_legado` → `para_locais` e variável `legado` → `locais`, sem tocar em chave do JSON público levantada na tarefa 1.2); verificar que `pytest` passa e que a busca por `tributos_legados` não acha nada fora de `bkp/` e `openspec/`
- [x] 9.2 Remover as pastas `app/services/`, `app/controllers/`, `app/models/`, `app/clients/` e `app/dados/` quando vazias; verificar que `ls app` mostra só `api`, `auditoria`, `calculo`, `comum`, `danfse`, `tributos` e os arquivos de topo

## 10. Guia e documentação

- [x] 10.1 Escrever `docs/mapa-do-codigo.md`: diagrama do fluxo de `/v1/calcular`, seção "quero atualizar X → abra Y" para cada tributo, variáveis (`config.py`, `comum/dominio.py`, `dados/`), JSON enviado à Receita (`ibs_cbs/payloads.py`) e de saída (`api/resposta.py`), direcionamento por regime (`ibs_cbs/regime.py` e `roteamento.py`) e a exceção `difal/` → `icms/`; verificar que todo caminho citado existe (`ls` em cada um)
- [x] 10.2 Colocar "Módulo/Camada: ... Responde: ..." na docstring de topo dos arquivos citados no guia, sem apagar comentários existentes; verificar com `git diff` que só as linhas de docstring de topo mudaram nesses arquivos
- [x] 10.3 Atualizar `docs/arquitetura.md`, `docs/api-json.md` (parágrafo das camadas), `docs/regras/README.md` (caminhos de `tabelas.py` e dos CSVs) e linkar o guia no `README.md`; verificar que as buscas por `models/tabelas`, `models/payloads`, `consolidacao.py`, `tributos_legados` e `app/dados` em `docs/` e `README.md` não acham nada

## 11. Conferência final

- [x] 11.1 Rodar `python -m pytest tests -q` e comparar com a linha de base da tarefa 1.1; verificar também `python -m app`, `python -c "import app.main"` e o build de `docker/app.Dockerfile`
- [x] 11.2 Rodar o app e chamar `POST /v1/calcular` com `exemplos/nfe-sp-sp-correta.xml` convertido em nota (ou os exemplos do `/docs`) antes e depois, e comparar o JSON; verificar que a saída é idêntica
- [x] 11.3 Confirmar com `git status` que nada em `calculadora-rtc-*`, `bkp/` e `docker-compose.yml` mudou além do previsto; verificar que a lista de arquivos alterados bate com o proposal
