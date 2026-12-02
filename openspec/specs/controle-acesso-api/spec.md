# controle-acesso-api Specification

## Purpose

Define como o `app` identifica quem chama, por chave de API no cabeçalho `X-API-Key`: criação, revogação e rotação de chaves, armazenamento só como hash, limite de falhas por IP, proteção do cabeçalho em logs e entrada externa somente por TLS via nginx.

## Requirements

### Requirement: Chave de API obrigatória nas rotas de negócio
Toda rota de cálculo e auditoria do `app` SHALL exigir uma chave de API válida no cabeçalho `X-API-Key`. Sem o cabeçalho, ou com chave desconhecida ou revogada, o sistema SHALL responder `401` sem executar o cálculo.

#### Scenario: Chamada sem cabeçalho
- **WHEN** um cliente chama `POST /v1/calcular` sem o cabeçalho `X-API-Key`
- **THEN** o sistema responde `401` e não chama as regras de tributos nem a calculadora da Receita

#### Scenario: Chave desconhecida
- **WHEN** um cliente envia uma `X-API-Key` que não existe no armazenamento
- **THEN** o sistema responde `401` com o mesmo corpo usado para cabeçalho ausente

#### Scenario: Chave válida
- **WHEN** um cliente envia uma chave ativa
- **THEN** o sistema processa a chamada e responde como responderia sem esta mudança

### Requirement: Qualquer chave ativa acessa as rotas de negócio
Nesta versão, uma chave ativa SHALL dar acesso a todas as rotas de cálculo e auditoria. O sistema NOT SHALL responder `403` por motivo de permissão de rota.

#### Scenario: Chave ativa em rota de auditoria
- **WHEN** um cliente com chave ativa chama uma rota de auditoria
- **THEN** o sistema processa a chamada normalmente

### Requirement: Chave de API obrigatória em toda rota pública
Toda rota pública SHALL exigir uma chave de API válida no cabeçalho `X-API-Key`, validada pelo nginx antes de repassar a requisição. Sem o cabeçalho, ou com chave desconhecida ou revogada, o sistema SHALL responder `401` sem chamar o `app` de negócio nem o `gerador-danfse`. O `app` SHALL validar a mesma chave nas suas rotas de negócio, como segunda verificação.

#### Scenario: Geração de DANFE sem chave
- **WHEN** um cliente chama `POST /danfse/api/danfse` sem `X-API-Key`
- **THEN** o nginx responde `401` e o `gerador-danfse` não recebe a requisição

#### Scenario: Geração de DANFE com chave válida
- **WHEN** um cliente chama `POST /danfse/api/danfse` com chave ativa
- **THEN** o nginx repassa ao `gerador-danfse` sem o prefixo `/danfse` e o PDF é devolvido como antes

#### Scenario: Cálculo com chave válida pelo nginx
- **WHEN** um cliente chama `POST /v1/calcular` com chave ativa
- **THEN** o nginx repassa ao `app` e a chamada é processada normalmente

#### Scenario: Acesso ao app sem passar pelo nginx
- **WHEN** uma chamada chega ao `app` sem `X-API-Key`, sem passar pelo nginx
- **THEN** o `app` responde `401`

### Requirement: Saúde interna sem chave, saúde pública com chave
As rotas de saúde SHALL ser acessíveis sem chave de API pela rede interna do `docker compose`, para os health checks. Pelo nginx, qualquer rota de saúde SHALL exigir chave.

#### Scenario: Health check interno
- **WHEN** o compose chama a rota de saúde pela rede interna, sem cabeçalho
- **THEN** o sistema responde normalmente, sem `401`

#### Scenario: Saúde pela entrada pública
- **WHEN** um cliente chama uma rota de saúde pelo nginx sem `X-API-Key`
- **THEN** o nginx responde `401`

### Requirement: Nome único por chave
Cada chave SHALL ter um nome obrigatório, que identifica o cliente ou sistema dono dela. O nome SHALL ser único entre todas as chaves, inclusive revogadas. Criar uma chave sem nome, ou com nome já usado, SHALL ser recusado.

#### Scenario: Criação sem nome
- **WHEN** o operador cria uma chave e informa nome vazio
- **THEN** o sistema recusa a criação e nada é gravado

#### Scenario: Nome repetido
- **WHEN** o operador cria uma chave com o nome `erp-principal` e já existe uma chave com esse nome
- **THEN** o sistema recusa a criação e informa que o nome já existe

#### Scenario: Rotação com novo nome
- **WHEN** o cliente `erp-principal` precisa de chave nova
- **THEN** a nova chave recebe outro nome, por exemplo `erp-principal-2`, e a antiga continua com o seu nome

### Requirement: Data de criação armazenada
O sistema SHALL gravar a data e hora de criação de cada chave, e essa data SHALL NOT mudar depois.

#### Scenario: Criação registra a data
- **WHEN** uma chave é criada
- **THEN** o armazenamento guarda a data e hora de criação junto com o nome

### Requirement: Listagem de chaves sem valor
O sistema SHALL listar todas as chaves com nome, prefixo, situação e data de criação. A listagem NOT SHALL mostrar o valor da chave nem o hash.

#### Scenario: Listar chaves
- **WHEN** o operador lista as chaves
- **THEN** cada linha mostra nome, prefixo, situação (ativa ou revogada) e data de criação, sem o valor

### Requirement: Chave guardada só como hash
O sistema SHALL armazenar apenas o hash SHA-256 de cada chave. O valor em claro SHALL ser mostrado uma única vez, na criação, e NOT SHALL ser recuperável depois.

#### Scenario: Criação de chave
- **WHEN** uma chave é criada
- **THEN** o valor em claro é exibido uma vez e o armazenamento contém somente o hash

### Requirement: Comparação de chave em tempo constante
O sistema SHALL comparar a chave recebida com os hashes armazenados sem vazar, por tempo de resposta, quanto do valor coincidiu.

#### Scenario: Chave com prefixo correto
- **WHEN** um cliente envia uma chave que coincide com os primeiros caracteres de uma chave ativa, mas não em todo o valor
- **THEN** o sistema responde `401` no mesmo tempo aproximado de uma chave totalmente errada

### Requirement: Revogação pelo nome, sem reinício
O operador SHALL revogar uma chave informando o seu nome. A revogação SHALL entrar em vigor sem reiniciar o serviço: a próxima chamada com essa chave recebe `401`. A revogação NOT SHALL apagar a linha da chave, que permanece para auditoria.

#### Scenario: Revogar por nome
- **WHEN** o operador revoga a chave `erp-principal`
- **THEN** a próxima chamada com essa chave recebe `401`, a listagem mostra a chave como revogada e a data de criação continua registrada

#### Scenario: Revogação isolada
- **WHEN** a chave `erp-principal` é revogada
- **THEN** as chamadas com a chave `portal-x` continuam sendo aceitas

#### Scenario: Nome inexistente
- **WHEN** o operador revoga um nome que não existe
- **THEN** o sistema informa que não há chave com esse nome e nada muda

### Requirement: Cabeçalho de chave fora de qualquer log
O valor do cabeçalho `X-API-Key` SHALL NOT aparecer em nenhuma saída do serviço: log da aplicação, log de acesso do servidor HTTP, mensagem de erro, traceback ou registro de auditoria.

#### Scenario: Chamada aceita e recusada
- **WHEN** chamadas com chave válida e com chave inválida são feitas, inclusive com erro interno
- **THEN** nenhuma linha de log contém o valor enviado no cabeçalho

#### Scenario: Registro de chamada
- **WHEN** uma chamada autenticada é registrada
- **THEN** o registro mostra nome da chave, rota, status e data, sem o valor, sem o hash e sem o corpo da nota

### Requirement: Limite de falhas de autenticação por IP
O sistema SHALL contar as respostas `401` por IP de origem. Ao atingir o limite de falhas dentro da janela, o sistema SHALL responder `429` com `Retry-After` às chamadas desse IP, antes de consultar qualquer chave, até o fim da janela. Chamadas com chave válida NOT SHALL ser contadas como falha.

#### Scenario: Bloqueio após falhas
- **WHEN** um IP envia o limite de chaves inválidas dentro da janela e depois envia uma chave válida
- **THEN** a chamada recebe `429` com `Retry-After` e a chave não é consultada

#### Scenario: Chave válida não conta
- **WHEN** um IP envia só chamadas com chave válida, em volume qualquer
- **THEN** nenhuma chamada recebe `429` por limite de IP

#### Scenario: Janela expira
- **WHEN** a janela de um IP bloqueado termina
- **THEN** as chamadas desse IP voltam a ser atendidas normalmente

#### Scenario: IP real atrás de proxy
- **WHEN** a chamada vem de um proxy listado em `IPS_PROXY_CONFIAVEIS` com `X-Forwarded-For`
- **THEN** o limite usa o IP do cliente indicado no cabeçalho
- **WHEN** a chamada vem de origem não listada com `X-Forwarded-For`
- **THEN** o cabeçalho é ignorado e o limite usa o IP de origem

### Requirement: Entrada externa somente por TLS via nginx
O tráfego externo SHALL chegar somente pelo nginx, por HTTPS. As portas do `app` e do `gerador-danfse` SHALL NOT ser acessíveis diretamente de fora da rede interna. O nginx SHALL definir `X-Forwarded-For` com o IP de origem da conexão, descartando qualquer valor enviado pelo cliente.

#### Scenario: Chamada por HTTP simples
- **WHEN** um cliente chama o endereço público por `http://`
- **THEN** o nginx redireciona para `https://` ou recusa a conexão, e a chave não é enviada em claro

#### Scenario: Acesso direto às portas internas
- **WHEN** um cliente de fora tenta acessar a porta 9000 ou 9001 diretamente
- **THEN** a conexão falha, porque essas portas não são publicadas no host

#### Scenario: Cabeçalho forjado
- **WHEN** um cliente envia `X-Forwarded-For` com um IP falso pelo nginx
- **THEN** o nginx substitui o valor pelo IP real da conexão antes de repassar ao `app`

### Requirement: Rota interna de validação não é pública
A rota interna de validação de chave SHALL NOT ser repassada pelo nginx. Um cliente externo que a chame SHALL receber `404`.

#### Scenario: Chamada externa à validação interna
- **WHEN** um cliente chama `/_interno/validar-chave` pelo nginx
- **THEN** o nginx responde `404`

### Requirement: Erro sem vazamento
A resposta `401` SHALL ter corpo padronizado e SHALL NOT revelar se uma chave existiu, foi revogada ou pertence a outro cliente.

#### Scenario: Chave revogada e chave inexistente
- **WHEN** uma chave revogada e uma chave inexistente são usadas na mesma rota
- **THEN** as duas respostas são idênticas em status e corpo
