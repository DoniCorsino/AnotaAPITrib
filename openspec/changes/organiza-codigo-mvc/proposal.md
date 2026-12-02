# Proposal

## Why

Para atualizar um tributo (uma alíquota de UF, um MVA, o formato do JSON da Receita) hoje é preciso abrir vários lugares de `app/`: o CSV em `app/dados/`, a leitura em `models/tabelas.py` (399 linhas, todos os tributos juntos) e a conta em `services/tributos/icms.py` (344 linhas, com ICMS próprio, DIFAL e ST misturados). O JSON enviado à Receita está em `models/payloads.py`, o de saída em `services/consolidacao.py`, e o nome `legado` esconde que são os tributos calculados localmente. A organização é por tipo de arquivo, não por assunto, então não existe um lugar isolado onde mexer em um tributo e terminar.

## What Changes

- Reorganizar `app/` por tributo: cada tributo vira uma pasta com a conta, a leitura das tabelas e os CSVs dele. Atualizar um tributo mexe em uma pasta só.
- Nova estrutura:
  - `app/tributos/icms/`, `difal/`, `st/`, `ipi/`, `pis_cofins/`, `ibs_cbs/`: cada um com `calculo.py`, `tabelas.py` (quando lê CSV) e `dados/` próprios. `ibs_cbs/` também reúne regime, roteamento, chamada à Receita e `payloads.py`.
  - `app/comum/`: o que mais de um tributo usa (leitor de CSV com vigência, tipos de domínio, erros, município, CNPJ, cliente HTTP, a tabela de UF `ufs.csv` que ICMS, DIFAL e auditoria leem, e as listas de NCM compartilhadas em `comum/dados/listas/`). Assim nenhum tributo importa de outro.
  - `app/calculo/`: a ordem do cálculo e o preparo da nota (`calculo.py`, `nota.py`, `tributos_locais.py`, `ncm.py`).
  - `app/auditoria/`: auditoria de XML.
  - `app/api/`: rotas HTTP, tradução de erros, CLI e o JSON de saída (`resposta.py`).
  - `app/config.py`, `app/main.py`: ficam.
- Dividir `models/tabelas.py` e `services/tributos/icms.py` pelos tributos acima. É divisão de código, não só mudança de pasta.
- Mover os CSVs de `app/dados/` para a pasta do tributo dono de cada um; os `scripts/atualizar_*.py` passam a escrever nos caminhos novos.
- Mover os testes para `tests/tributos/<tributo>/` quando pertencem a um módulo.
- Rede de segurança: antes de mover qualquer coisa, salvar as respostas atuais de `/v1/calcular` para várias notas (SP→SP, SP→RJ, ST, DIFAL, Simples, MEI, exportação) em um teste de "respostas salvas", que compara a saída depois de cada módulo. Também um teste que abre todos os CSVs de todos os módulos e falha se sobrar CSV fora do pacote.
- Trabalhar numa branch própria, com um commit por grupo de tarefas, sobre um estado limpo do git (a unificação em `app/` commitada antes).
- Renomear `tributos_legados` → `tributos_locais` (módulo, funções e variável `legado` → `locais`) e o enum de `models/regime.py` → `RegimeCalculadora`, em `tributos/ibs_cbs/`.
- Novo guia `docs/mapa-do-codigo.md`: "se você quer atualizar X, abra a pasta Y", ligado a partir do `README.md`.
- Fora do escopo: regras de cálculo, formato do JSON da API, `bkp/`, as pastas `calculadora-rtc-*` (Java/Go, intocáveis), NFC-e, NFS-e e devolução.

## Capabilities

### New Capabilities

Nenhuma. É refactor de organização; nenhum requisito de comportamento muda (`skip_specs: true`).

### Modified Capabilities

Nenhuma.

## Impact

- Código: `app/` inteiro (movimentos, divisão de `tabelas.py` e `icms.py`, imports) e o carregamento dos CSVs (`resources.files("app")` hoje aponta para `app/dados`).
- Empacotamento: `pyproject.toml` e `docker/app.Dockerfile` precisam incluir os CSVs nas novas pastas.
- Scripts: `scripts/atualizar_*.py` (caminhos de saída dos CSVs).
- Testes: `tests/` reorganizado por módulo, com imports novos, mais o teste de respostas salvas e o teste de carga dos CSVs.
- Docs: `README.md`, `docs/arquitetura.md`, `docs/api-json.md`, `docs/regras/README.md`, novo `docs/mapa-do-codigo.md`.
- API HTTP, JSON de entrada e saída, variáveis de ambiente e conteúdo dos CSVs: sem alteração. A suíte de testes deve passar igual antes e depois.
