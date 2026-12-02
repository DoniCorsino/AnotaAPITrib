# Arquitetura

A API de cálculo (`app`) recebe a nota, calcula os tributos atuais com as regras de `app/tributos/` e depois o IBS/CBS na calculadora oficial da Receita, escolhida pelo regime do emitente. O resultado volta num JSON só. O formato do JSON está em [api-json.md](api-json.md).

## Containers

```mermaid
flowchart LR
    cliente([Cliente / emissor de NF-e])

    subgraph compose["docker compose (rede interna)"]
        direction LR
        nginx["nginx<br/>HTTPS :443<br/>exige X-API-Key em toda rota"]
        service["app<br/>FastAPI :8000 (interno)<br/>POST /v1/calcular<br/>ICMS, DIFAL, ST, IPI, PIS/COFINS"]
        regular["regime-regular<br/>Java :8080<br/>IBS/CBS - Lucro Real/Presumido"]
        simples["simples-nacional<br/>Java :8082<br/>IBS/CBS - Simples"]
        danfse["gerador-danfse<br/>Go :8080 (interno)<br/>fora do cálculo"]
    end

    cliente -- "única porta aberta: 443, /v1/ e /danfse/" --> nginx
    nginx -- "/v1/ (valida chave antes)" --> service
    nginx -- "/danfse/ (valida chave antes)" --> danfse
    service -- "2º regime real/presumido" --> regular
    service -- "2º regime simples" --> simples
    service -. "/_interno/validar-chave" .-> nginx
```

## Fluxo de uma chamada

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente
    participant S as app (controllers e services)
    participant T as app/tributos
    participant R as Calculadora da Receita

    C->>S: POST /v1/calcular (nota + ibs_cbs por item)
    S->>S: lê emitente.regime e valida município x UF
    S->>T: chamada em memória (sem os campos de IBS/CBS)
    T-->>S: ICMS, DIFAL, ST, IPI, PIS, COFINS e valor_operacao

    alt regime real ou presumido
        S->>R: regime-regular (base = valor menos ICMS, PIS, COFINS)
    else regime simples
        S->>R: simples-nacional (base = valor da operação)
    else regime mei
        S-->>S: IBS/CBS NAO_APLICAVEL, sem chamar a Receita
    end

    R-->>S: CBS e IBS por item (ou erro, ex.: REG-037)
    S-->>C: JSON único: tributos atuais + ibs_cbs + totais + estado_ibs_cbs
```

## Regras que o desenho mostra

- **Ordem fixa.** As regras de `app/tributos/` rodam primeiro, porque a base do IBS/CBS desconta ICMS, PIS e COFINS.
- **Origem do IBS/CBS.** Vem só das calculadoras da Receita. O `app` traduz o formato e junta as respostas.
- **Sucesso parcial.** Se a Receita falhar num item, os tributos atuais voltam normalmente. Só o `ibs_cbs` daquele item traz o erro.
- **Exposição.** Só o nginx publica porta (443). Ele termina TLS e exige `X-API-Key` em toda rota pública, validando a chave no `app` por `auth_request`. `app` e `gerador-danfse` ficam só na rede interna. Detalhes em [acesso à API](#acesso-à-api).

## Acesso à API

- Cada chave pertence a um nome (ex.: `erp-principal`). Só o hash SHA-256 fica no SQLite (`CHAVES_DB_PATH`, volume `chaves`).
- Criar: `make chave` (pede o nome). Listar: `make chaves`. Revogar: `make revogar NOME=<nome>`.
- Rotas públicas: `https://<host>/v1/...` (cálculo e auditoria) e `https://<host>/danfse/...` (DANFSe, sem o prefixo `/danfse` no gerador).
- Sem chave válida, `401`. IP com falhas demais na janela, `429` com `Retry-After`.
- Backup: o arquivo `chaves.db` do volume `chaves` entra no backup da infraestrutura. Restaurar o backup mantém as chaves válidas.

## Camadas do código (`app/`)

| Pasta | Papel |
|---|---|
| `api/` | Rotas HTTP, tradução de erros, o CLI (`python -m app`) e o JSON de saída (`resposta.py`). Sem regra de negócio. |
| `calculo/` | A ordem do cálculo (`calculo.py`), o preparo e a validação da nota (`nota.py`), a chamada aos tributos locais (`tributos_locais.py`) e a consulta de NCM (`ncm.py`). |
| `tributos/` | Um módulo por tributo: `icms/`, `difal/`, `st/`, `ipi/`, `pis_cofins/` e `ibs_cbs/`. Cada um tem a conta (`calculo.py`), a leitura das tabelas com vigência (`tabelas.py`) e os CSVs (`dados/`). `ibs_cbs/` também escolhe a calculadora pelo regime (`regime.py`, `roteamento.py`), chama a Receita (`receita.py`) e monta o JSON dela (`payloads.py`). |
| `auditoria/` | Auditoria de NF-e em XML. |
| `danfse/` | Repasse do XML da NFS-e ao gerador de PDF. |
| `comum/` | O que mais de um tributo usa: tipos, erros, CNPJ, município, HTTP (um pool só, com timeout), leitor de CSV, alíquotas de UF e por produto, listas de NCM. |

O guia "quero mudar X, abra Y" está em [mapa-do-codigo.md](mapa-do-codigo.md).
