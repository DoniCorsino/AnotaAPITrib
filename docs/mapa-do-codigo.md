# Mapa do código

Este guia responde uma pergunta: **"quero mudar X, qual arquivo eu abro?"** O código de `app/` é organizado por assunto. Cada tributo tem uma pasta com a conta, a leitura das tabelas e os CSVs dele. Atualizar um tributo mexe em uma pasta só. Como cada arquivo é escrito (ordem das seções e das funções): [padrao-de-codigo.md](padrao-de-codigo.md).

## Visão geral de `app/`

```
app/
  main.py  __main__.py  config.py     monta o servidor, entrada de linha de comando, variáveis de ambiente
  api/        rotas HTTP, erros, CLI, exemplos do /docs e o JSON de saída (resposta.py); interno.py é a rota do nginx
  acesso/     chaves de API: geração, hash, armazenamento SQLite, limite de falhas por IP, CLI de chaves
  calculo/    a ordem do cálculo, o preparo da nota, a consulta de NCM
  tributos/
    icms/        calculo.py  tabelas.py  dados/beneficios.csv
    difal/       calculo.py
    st/          calculo.py  tabelas.py  dados/{mva,st_acordos,cest}.csv
    ipi/         calculo.py  tabelas.py  dados/tipi.csv
    pis_cofins/  calculo.py  tabelas.py  dados/pis_cofins_monofasico.csv
    ibs_cbs/     regime.py  roteamento.py  receita.py  payloads.py  tabelas.py  dados/cclass_trib.csv
    calculo.py   roda IPI, depois ICMS (com ST e DIFAL), depois PIS/COFINS
  auditoria/  confere uma NF-e em XML contra o cálculo
  danfse/     repassa o XML da NFS-e ao gerador de PDF (fora do cálculo)
  comum/      o que mais de um tributo usa: tipos, erros, CNPJ, município, HTTP, leitor de CSV,
              alíquota interna das UFs e por produto, listas de NCM
```

## Como uma chamada de `POST /v1/calcular` anda

```mermaid
flowchart TD
    R["api/calculo.py<br/>recebe a nota"] --> C["calculo/calculo.py<br/>manda em ordem"]
    C --> RG["tributos/ibs_cbs/regime.py<br/>lê emitente.regime"]
    C --> N["calculo/nota.py<br/>confere e prepara a nota"]
    C --> L["calculo/tributos_locais.py<br/>chama o cálculo local"]
    L --> T["tributos/calculo.py<br/>IPI, ICMS, PIS/COFINS"]
    T --> I["tributos/ipi"]
    T --> M["tributos/icms<br/>(chama st e difal)"]
    T --> P["tributos/pis_cofins"]
    C --> RT["tributos/ibs_cbs/roteamento.py<br/>escolhe a calculadora pelo regime"]
    RT --> RC["tributos/ibs_cbs/receita.py<br/>monta, envia e lê"]
    RC --> PL["tributos/ibs_cbs/payloads.py<br/>o JSON da Receita"]
    RC --> H["comum/http.py<br/>HTTP"]
    C --> J["api/resposta.py<br/>junta tudo no JSON final"]
```

A ordem é fixa: os tributos locais rodam primeiro, porque a base do IBS/CBS desconta ICMS, PIS e COFINS.

## Quero atualizar... abra...

| Quero mudar | Abra |
|---|---|
| Alíquota interna de ICMS de uma UF, FCP, ou o método do DIFAL da UF | `app/comum/dados/ufs.csv` (leitura em `app/comum/ufs.py`) |
| Alíquota de ICMS para um produto numa UF (ex.: SP 12% em ferro e aço) | `app/comum/dados/aliquotas_produto.csv` |
| Benefício fiscal de ICMS (redução de base, isenção, diferimento) | `app/tributos/icms/dados/beneficios.csv` (leitura em `app/tributos/icms/tabelas.py`) |
| Conta do ICMS próprio | `app/tributos/icms/calculo.py` |
| UFs que põem o IBS/CBS na base do ICMS | `app/tributos/icms/dados/base_ibs_cbs.csv` |
| Como o IBS/CBS entra na base do ICMS (2027) | `app/calculo/icms_com_ibs_cbs.py` |
| Conta do DIFAL | `app/tributos/difal/calculo.py` |
| MVA, acordo de ST entre UFs, CEST | `app/tributos/st/dados/{mva,st_acordos,cest}.csv` |
| Conta da ST | `app/tributos/st/calculo.py` |
| Alíquota de IPI por NCM (TIPI) | `app/tributos/ipi/dados/tipi.csv` |
| NCMs de PIS/COFINS monofásico | `app/tributos/pis_cofins/dados/pis_cofins_monofasico.csv` |
| Listas de NCM (anexos da LC 214, Conv. 52/91, Lei 10.485) | `app/comum/dados/listas/` |
| Classificação tributária cClassTrib do IBS/CBS | `app/tributos/ibs_cbs/dados/cclass_trib.csv` |
| Formato do JSON enviado ou lido da Receita | `app/tributos/ibs_cbs/payloads.py` |
| Endereço de uma calculadora da Receita | variável de ambiente (`app/config.py`) e `app/tributos/ibs_cbs/roteamento.py` |
| Qual calculadora atende cada regime | `app/tributos/ibs_cbs/regime.py` e `roteamento.py` |
| Formato do JSON de resposta | `app/api/resposta.py` (documentado em [api-json.md](api-json.md)) |
| Uma rota ou o texto de um erro HTTP | `app/api/` (`calculo.py`, `auditoria.py`, `danfse.py`, `erros.py`) |
| Como a nota de entrada é validada | `app/calculo/nota.py` e `app/comum/entrada.py` |
| A auditoria de XML | `app/auditoria/auditoria.py` |

Cada linha mexe só nos arquivos dela. As tabelas são lidas por data de vigência: ao mudar uma alíquota, acrescente uma linha nova com a data de início em vez de apagar a antiga.

## Onde está...

**Onde as variáveis são declaradas.**
- Endereços, tempos e limites: `app/config.py`, todos por variável de ambiente.
- Tipos da nota (`Nota`, `Item`, `Participante`, `Tributo`) e constantes (`UFS`, `ZERO`): `app/comum/dominio.py`.
- Valores de alíquota: nos CSVs `dados/`, nunca no código.

**Onde fica a lógica.** A ordem do cálculo está em `app/calculo/calculo.py`. A conta de cada tributo está em `app/tributos/<tributo>/calculo.py`. `app/tributos/calculo.py` roda IPI, ICMS e PIS/COFINS nessa ordem.

**De onde vêm as alíquotas.** Dos CSVs de `dados/`, lidos por `tabelas.py` do tributo (ou por `app/comum/ufs.py` e `app/comum/aliquotas_produto.py` para a alíquota interna). O leitor comum está em `app/comum/leitor.py`.

**Onde o JSON é criado.**
- JSON que vai para a Receita: `montar_regular` e `montar_simples` em `app/tributos/ibs_cbs/payloads.py`.
- JSON que a API devolve: `juntar` em `app/api/resposta.py`.

**Onde a requisição à Receita é feita.** `calcular_ibs_cbs` em `app/tributos/ibs_cbs/receita.py` monta o JSON, envia pelo `app/comum/http.py` (um pool só, com tempo limite) e traduz a resposta ou o erro de cada item. Se a Receita falhar, os tributos locais continuam valendo.

**Como o regime escolhe a calculadora.** `obter_regime` em `app/tributos/ibs_cbs/regime.py` lê `emitente.regime` e devolve `REGULAR` (real ou presumido), `SIMPLES` ou `MEI`. `rota_para` em `app/tributos/ibs_cbs/roteamento.py` devolve o endereço e as funções de montar e ler daquele regime. MEI não chama a Receita.

## Quem pode importar de quem

- `st/` e `difal/` importam só de `comum/`.
- `icms/calculo.py` chama `st/calculo.py` e `difal/calculo.py`, porque o ICMS próprio entra na conta da ST e do DIFAL.
- `tributos/calculo.py` chama `ipi`, `icms` e `pis_cofins`.
- `api/` e `calculo/` usam os tributos. Nenhum tributo importa de `api/`.

## Atualizar as tabelas por script

Os scripts de `scripts/` regravam os CSVs a partir das fontes oficiais:

| Script | Grava |
|---|---|
| `atualizar_tipi.py` | `app/tributos/ipi/dados/tipi.csv` |
| `atualizar_monofasicos.py` | listas da Lei 10.485 em `app/comum/dados/listas/` |
| `atualizar_convenios.py` | `app/tributos/st/dados/cest.csv` e listas do Conv. 52/91 |
| `atualizar_reforma.py` | `app/tributos/ibs_cbs/dados/cclass_trib.csv` e listas da LC 214 |

## Testes

Cada tributo tem os testes em `tests/tributos/<tributo>/`. Os de `comum/` ficam em `tests/comum/` e os da auditoria em `tests/auditoria/`. As rotas ficam em `tests/api/`.

Duas redes de segurança valem para qualquer mudança:
- `tests/respostas_salvas/` guarda a resposta completa de `POST /v1/calcular` para 34 situações (cada tributo, cada regime, falhas da Receita). Qualquer mudança no JSON quebra o teste. Para mudar de propósito, rode `REGRAVAR=1 python -m pytest tests/respostas_salvas` e confira a diferença no `git diff`.
- `tests/test_csvs.py` abre todos os CSVs e falha se um estiver vazio, com data inválida ou fora de uma pasta `dados/`.

## O que não é código da API

- `calculadora-rtc-*`: as calculadoras oficiais da Receita (Java e Go). Só leitura.
- `bkp/`: cópia antiga, fora do controle de versão.
- `docs/regras/`: as regras de cálculo, conferidas contra o texto dos atos.
