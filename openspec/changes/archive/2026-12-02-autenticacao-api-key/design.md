# Design

## Context

O `app` é um FastAPI em um único container (`app/main.py`), com rotas em `app/api/` e configuração por variável de ambiente em `app/config.py`. Hoje não há autenticação nem banco de dados. A única porta exposta é a 9000 (`docs/arquitetura.md`). Os comportamentos exigidos estão em `specs/controle-acesso-api/spec.md`; este documento decide como implementar.

## Goals / Non-Goals

**Goals:**
- Chave por cliente, criada, revogada e rotacionada sem reiniciar o serviço.
- Nenhum valor de chave em claro depois da criação, nem em disco, nem em log.
- Zero dependência nova (biblioteca padrão: `sqlite3`, `hashlib`, `hmac`, `secrets`).
- Gestão por linha de comando.

**Non-Goals:**
- Permissão por rota (escopos). Qualquer chave ativa acessa as rotas de negócio.
- Limite de uso por chave. Vai para mudança própria, que precisará de contador compartilhado.
- Limite de volume de requisições válidas por IP. Nesta mudança o limite por IP conta só falhas (D8).
- Múltiplas réplicas. Ver Risks.

## Decisions

### D1. Armazenamento: SQLite, lido a cada chamada

Chaves ficam em uma tabela `chaves` de um arquivo SQLite, com caminho em `CHAVES_DB_PATH` (padrão: volume do container, ex.: `/dados/chaves.db`). Colunas: `nome` (único), `hash` (indexado), `prefixo`, `situacao` (`ativa` ou `revogada`), `criada_em` (data e hora, gravada na criação e nunca alterada). Não há tabela de clientes separada: o `nome` da chave identifica o cliente ou sistema dono.

A validação consulta o banco a cada requisição. Não há cache. Isso garante que revogação vale na chamada seguinte. Se a consulta por requisição pesar no futuro, um cache de poucos segundos é aceitável, desde que a spec continue valendo.

Alternativas descartadas:
- **Variável de ambiente com lista de hashes**: revogar ou criar chave exige alterar o compose e reiniciar o container, o que quebra a exigência de rotação sem reinício.
- **Postgres**: adiciona serviço ao compose só para isso. Reavaliar com mais de uma réplica.
- **Cofre externo (Vault, secret manager de nuvem)**: complexidade operacional fora de proporção hoje.

A camada de acesso fica atrás de uma interface pequena (buscar por hash, criar, revogar, listar), então trocar o armazenamento não muda a spec.

### D2. Formato da chave e hash

- Formato: `anota_<ambiente>_<32 bytes aleatórios em base64url>`, gerado com `secrets.token_urlsafe`.
- Armazenado: SHA-256 do valor completo, em coluna indexada `hash`. Um prefixo curto (primeiros caracteres após o ambiente) fica em claro só para identificação na listagem.
- **Geração**: a chave é criada pelo sistema, nunca digitada por pessoa. Ela sai do gerador aleatório do Python (`secrets`), que é criptograficamente seguro:
  ```python
  valor = f"anota_{ambiente}_{secrets.token_urlsafe(32)}"
  hash_armazenado = hashlib.sha256(valor.encode()).hexdigest()
  ```
  O comando de uso é `make chave`, que pede o nome da chave e chama `criar-chave` dentro do container `app` (ver D5). O `valor` é impresso uma única vez e não é gravado em lugar nenhum além do hash.
- **Por que SHA-256 e não bcrypt/argon2**: a chave tem 256 bits de entropia aleatória. Não há o que quebrar por força bruta, e hash lento só custaria latência em toda chamada. Isso só vale porque a chave é gerada pelo sistema; nunca aceitar senha escolhida por humano nesse armazenamento.
- **Comparação em tempo constante**: a busca é por igualdade do hash inteiro no índice, então o tempo não revela prefixo. Se a validação passar a comparar valores em Python (ex.: contra lista em memória), usar `hmac.compare_digest`. A spec "Comparação de chave em tempo constante" é atendida por essa regra.

### D3. Validação na entrada da rota

Uma dependência do FastAPI aplicada ao router de negócio (`calculo`, `auditoria`). A rota de saúde fica fora desse router.

Fluxo:
1. Lê `X-API-Key`. Ausente → `401`.
2. Calcula o SHA-256 e busca na tabela. Não encontrada ou revogada → `401` com o mesmo corpo.
3. Executa a rota.

Não há etapa de permissão por rota nesta versão.

### D4. Proteção do cabeçalho em log

Três fontes de risco, cada uma com tratamento:
- **Log da aplicação**: a dependência nunca registra o cabeçalho; registra só cliente ou prefixo, rota, status e duração.
- **Log de acesso do uvicorn**: por padrão registra método, caminho e status, não cabeçalhos. Confirmar na configuração de execução e desligar qualquer opção que registre cabeçalhos.
- **Erros e tracebacks**: o tratador de erros de `app/api/erros.py` não pode incluir `request.headers` na resposta nem no log. Um teste força erro interno em rota autenticada e procura o valor da chave na saída.

### D5. Gestão por CLI

Comandos em `app/api/cli.py`:
- `criar-chave <nome>`: gera a chave (ver D2), grava nome, hash, prefixo e data, e imprime o valor uma única vez. Recusa nome vazio ou repetido.
- `listar-chaves`: nome, prefixo, situação e data de criação; nunca o valor.
- `revogar-chave <nome>`: marca a chave como `revogada`. Não apaga a linha.

Atalhos no `Makefile`, que só chamam os comandos acima dentro do container `app`:
```
chave:
	@read -p "Nome da chave: " nome; docker compose exec app python -m app.api.cli criar-chave "$$nome"

chaves:
	docker compose exec app python -m app.api.cli listar-chaves

revogar:
	docker compose exec app python -m app.api.cli revogar-chave $(NOME)
```
Uso: `make chave` (pede o nome), `make chaves`, `make revogar NOME=erp-principal`.
O `read -p` depende de shell POSIX; o `make` precisa estar instalado onde for rodado.

A CLI escreve direto no SQLite. Como o `app` lê a cada chamada, a revogação vale na requisição seguinte.

### D6. Erros

Corpo padrão `{"erro": "chave_ausente_ou_invalida", "mensagem": "..."}` com status `401`, definido em `app/api/erros.py`. A mesma resposta cobre cabeçalho ausente, chave desconhecida e chave revogada.

### D7. Flag de migração

`AUTENTICACAO_OBRIGATORIA` (padrão `false`) em `app/config.py`. Serve só para subir o código sem quebrar clientes antes da entrega das chaves. Depois da migração, o valor vira `true` e a flag pode ser removida em mudança futura.

### D8. Limite de falhas por IP

- **O que conta**: só respostas `401` (chave ausente, desconhecida ou revogada). Chamada com chave válida não é contada nem bloqueada por IP.
- **Bloqueio**: quando um IP acumula `LIMITE_FALHAS_POR_IP` falhas (padrão `20`) dentro de `JANELA_SEGUNDOS` (padrão `60`), as chamadas desse IP recebem `429` com `Retry-After` até o fim da janela. A verificação é feita antes de consultar o armazenamento, então um IP bloqueado não testa chave nenhuma.
- **Contador**: compartilhado entre workers, numa tabela `falhas_ip` no mesmo SQLite (`ip` como chave, `inicio_janela`, `contagem`). Incremento e checagem em transação. Motivo: o compose sobe o `app` com `WORKERS: 4` (`docker/app.Dockerfile`), então um dict em memória daria até 4× o limite. Custo: cada `401` vira uma escrita no SQLite; sob flood, isso é o gargalo. Se medir problema, a alternativa é `WORKERS=1` ou armazenamento em memória compartilhado.
- **IP real**: com o nginx na frente (D10), `request.client.host` é sempre o IP do nginx. O uvicorn lê `X-Forwarded-For` só da origem listada em `IPS_PROXY_CONFIAVEIS` (IP do container nginx na rede do compose), usando `--proxy-headers` e `--forwarded-allow-ips`. Cabeçalho de outra origem é ignorado, senão o cliente forja o IP e escapa do bloqueio.
- **Limitação de NAT**: sistemas que saem pelo mesmo IP público compartilham o bloqueio. Se um deles mandar chave inválida, os outros também são bloqueados por até `JANELA_SEGUNDOS`. Mitigação: monitorar `429` no log e corrigir a chave do sistema afetado.

### D10. nginx como ponto de entrada

- nginx é o único serviço com `ports` publicado (443 e, se houver, 80 só para redirecionar). `app` e `gerador-danfse` ficam só na rede interna do compose; o `ports` deles vai para `expose` ou é removido.
- TLS: certificado no nginx, `ssl_protocols TLSv1.2 TLSv1.3`. Origem do certificado (Let's Encrypt, certificado da empresa) é decisão de infraestrutura, fora desta change.
- Repasse: `proxy_set_header X-Forwarded-For $remote_addr;` (sobrescreve, não acrescenta). Com isso o `app` recebe um único IP confiável.
- Rotas públicas: `/v1/` para o `app` e `/danfse/` para o `gerador-danfse` (prefixo removido). Todas passam por `auth_request`. `/_interno/` não é repassado. Nenhuma outra rota é repassada.
- Health do compose continua pela rede interna, sem passar pelo nginx.
- Limite de tamanho do corpo no nginx (`client_max_body_size`) igual ou acima do limite de XML do `app` (5 MiB), para o nginx não cortar antes da aplicação.

### D9. Chave validada no nginx via `auth_request`; gerador atrás do nginx

- O nginx checa a chave em toda rota pública com `auth_request` para uma rota interna do `app` (ex.: `GET /_interno/validar-chave`), que só a rede interna alcança. O `app` valida a chave e responde `204` ou `401`. A lógica de chave fica num lugar só.
- O `app` repete a mesma validação na dependência de D3 em `/v1/...`. É redundância proposital: se alguém chamar o `app` sem passar pelo nginx, ainda assim exige chave.
- `gerador-danfse` fica sem chave própria e sem porta publicada. O nginx repassa `/danfse/` para ele, removendo o prefixo. Não muda código nesta change; é um serviço Go separado.
- Custo: cada requisição pública faz uma consulta extra ao `app`. Se o `app` cair, o nginx responde `500` e nada passa (falha fechada).
- Respostas `401` do nginx e do `app` usam o mesmo corpo de D6.

## Risks / Trade-offs

- **[Tentativa de adivinhar chave por força bruta]** → 256 bits de entropia tornam inviável. O limite por IP (D8) contém o volume de tentativas.
- **[Múltiplas réplicas]** → Sem limite de uso, a revogação continua consistente porque o armazenamento é o mesmo SQLite, mas um SQLite local por réplica não compartilha revogação. Com mais de uma réplica, trocar para armazenamento compartilhado (Postgres) é obrigatório. Isso precisa ser decidido antes de escalar.
- **[Arquivo SQLite perdido ou corrompido derruba todos os clientes]** → Volume persistente no compose e backup junto com a infraestrutura. Restaurar backup mantém as chaves válidas.
- **[Chave vazada num cliente]** → Revogação imediata e rotação com janela de transição (spec). O cliente guarda a chave no próprio cofre; ela não é recuperável no `app`.
- **[Cabeçalho vazado em log]** → D4 e teste de regressão.
- **[Chave trafegando em texto claro]** → Sem TLS na frente do `app`, o cabeçalho `X-API-Key` vai em claro pela rede. Mitigação: o deploy só acontece com o nginx (D10) na frente, com TLS, e com a porta 9000 não publicada no host e o `gerador-danfse` sem porta publicada (tarefa 6.4).
- **[Cliente antigo quebra no deploy]** → É o `BREAKING` do proposal. Mitigado pela flag D7 e pela janela de migração.

## Migration Plan

1. Implementar com `AUTENTICACAO_OBRIGATORIA=false`.
2. Criar chaves por CLI (`make chave`); entregar a chave ao ERP e aos demais sistemas.
3. Clientes passam a enviar `X-API-Key`. Monitorar o log: chamadas sem chave aparecem como `401`.
4. Subir o nginx com TLS e confirmar que as portas internas não respondem de fora (tarefa 6.4).
5. Ligar `AUTENTICACAO_OBRIGATORIA=true` no compose de produção.
6. **Rollback**: voltar a flag para `false`. Nenhuma migração de dados é irreversível.

## Open Questions

- Clientes atuais do gerador na porta 9001: confirmar com `docker compose logs gerador-danfse` quais IPs chamam `POST /api/danfse`, para avisar antes do corte.
- Prefixo `/danfse/` é escolha deste design. Trocar só se o time preferir outro nome, antes do deploy.
