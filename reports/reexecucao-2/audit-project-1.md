```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python (versão não declarada; .venv local em 3.12.10)
Framework:     Flask 3.1.1 (requirements.txt; Werkzeug 3.1.9 resolvido na .venv)
Dependencies:  flask==3.1.1, flask-cors==5.0.1, sqlite3 (stdlib), werkzeug.security (hash de senha)
Domain:        E-commerce (produtos, usuários, pedidos, itens de pedido, relatório de vendas)
Architecture:  Em camadas (MVC) — create_app() em src/app.py monta models, services, controllers e rotas; restam falhas de integridade e autorização
Entry point:   app.py (python app.py, porta 5000 por padrão, configurável via PORT)
Source files:  28 files analyzed | ~994 lines of code
DB tables:     produtos, usuarios, pedidos, itens_pedido (SQLite)
Endpoints:     19 (ver inventário)
================================
```

```
================================
ARCHITECTURE AUDIT REPORT
================================
Project: code-smells-project
Stack:   Python 3.12 + Flask 3.1.1
Files:   28 analyzed | ~994 lines of code
Date:    2026-12-23
```

## Summary
CRITICAL: 0 | HIGH: 3 | MEDIUM: 5 | LOW: 2

| # | Severity | ID | Finding | Location |
|---|---|---|---|---|
| 1 | HIGH | AP04 | Pedido criado em nome de qualquer usuário, sem autenticação | src/views/routes.py:33, src/controllers/pedido_controller.py:10-15, src/services/pedido_service.py:26-35, src/controllers/usuario_controller.py:23-26 |
| 2 | HIGH | AP06 | Console SQL devolve o hash de senha dos usuários | src/services/admin_service.py:42-59, src/database.py:69-73 |
| 3 | HIGH | AP10 | Exclusão de produto deixa itens de pedido órfãos | src/models/produto_model.py:57-60, src/services/produto_service.py:35-38, src/database.py:33-39, src/database.py:63-66 |
| 4 | MEDIUM | AP09 | Service administrativo acoplado ao SQLite | src/services/admin_service.py:2, src/services/admin_service.py:4, src/services/admin_service.py:22, src/services/admin_service.py:36-39, src/services/admin_service.py:50-57, src/controllers/admin_controller.py:1, src/controllers/admin_controller.py:27 |
| 5 | MEDIUM | AP10 | Cancelamento de pedido não devolve o estoque | src/models/pedido_model.py:69-74, src/services/pedido_service.py:76-81, src/services/notification_service.py:17-18 |
| 6 | MEDIUM | AP10 | E-mail único não garantido pelo banco; seed duplica contas | src/database.py:18-25, src/database.py:88-99, src/services/usuario_service.py:41-43 |
| 7 | MEDIUM | AP15 | Entradas inválidas causam 500 ou são gravadas | src/controllers/pedido_controller.py:11-14, src/controllers/pedido_controller.py:24-25, src/controllers/usuario_controller.py:17-20, src/controllers/usuario_controller.py:24-25, src/controllers/admin_controller.py:35-36, src/services/produto_service.py:5-6, src/services/produto_service.py:42-64, src/services/pedido_service.py:14-15 |
| 8 | MEDIUM | AP16 | Formatos de erro diferentes e tratamento fora do handler central | src/middlewares/error_handler.py:18-19, src/controllers/admin_controller.py:25-28, src/controllers/admin_controller.py:37-38, src/middlewares/auth.py:23-24 |
| 9 | LOW | AP19 | Status de pedido como literal na notificação | src/services/notification_service.py:15, src/services/notification_service.py:17 |
| 10 | LOW | AP20 | Parâmetro `id` esconde a função nativa | src/controllers/produto_controller.py:22, src/controllers/produto_controller.py:39, src/controllers/produto_controller.py:43, src/controllers/usuario_controller.py:13 |

Os comportamentos descritos nos findings 1, 2, 3, 5, 7 e 8 e a duplicação do seed (finding 6) foram reproduzidos contra um banco temporário. A corrida do cadastro no finding 6 vem da leitura do código.

## Findings

### 1. [HIGH] AP04 — Pedido criado em nome de qualquer usuário, sem autenticação
File: src/views/routes.py:33, src/controllers/pedido_controller.py:10-15, src/services/pedido_service.py:26-35, src/controllers/usuario_controller.py:23-26
Evidence: `rule("/pedidos", "criar_pedido", pedidos.criar, methods=["POST"])` e `self.service.criar(dados.get("usuario_id"), dados.get("itens", []))`
Description: `POST /pedidos` é público e confia no `usuario_id` do body; só confere se o usuário existe. `POST /login` valida a senha, mas não emite token nem sessão, então nenhuma rota consegue saber quem está chamando. Severidade ajustada de CRITICAL para HIGH: a falha não lê dados nem dá acesso administrativo.
Impact: Qualquer pessoa registra pedidos em nome de um cliente e zera o estoque. No teste, um pedido anônimo para o usuário 2 levou o estoque do produto 1 de 10 para 0.
Recommendation: (a) `POST /login` passa a devolver um token assinado com `SECRET_KEY` e com validade; (b) `POST /pedidos` exige esse token e usa o usuário dele, recusando `usuario_id` divergente (playbook T6b). Muda o contrato de `/pedidos` e exige `SECRET_KEY` fixa no ambiente, portanto **depende de decisão do usuário antes da Fase 3**.

### 2. [HIGH] AP06 — Console SQL devolve o hash de senha dos usuários
File: src/services/admin_service.py:42-59, src/database.py:69-73
Evidence: `linhas = [dict(r) for r in conn.execute(sql).fetchall()]`
Description: `POST /admin/query` está limitado a uma consulta em conexão read-only, mas lê qualquer coluna, inclusive `usuarios.senha`. No teste, `SELECT email, senha FROM usuarios` devolveu os hashes scrypt. Também não há limite de tempo ou de linhas. Severidade ajustada de CRITICAL para HIGH: exige o token de admin e o valor é um hash adaptativo, não a senha.
Impact: Um token de admin vazado entrega os hashes de todas as contas para quebra offline; uma consulta recursiva sem fim prende o processo.
Recommendation: (a) negar a leitura de `usuarios.senha` na conexão read-only com `set_authorizer`; (b) limitar o tempo de execução com `set_progress_handler`; (c) limitar as linhas devolvidas (playbook T14 + T6b).

### 3. [HIGH] AP10 — Exclusão de produto deixa itens de pedido órfãos
File: src/models/produto_model.py:57-60, src/services/produto_service.py:35-38, src/database.py:33-39, src/database.py:63-66
Evidence: `db.execute("DELETE FROM produtos WHERE id = ?", (produto_id,))`
Description: O `DELETE` não tem política para `itens_pedido.produto_id`. O schema não declara chave estrangeira e a conexão não liga `PRAGMA foreign_keys`, então o banco também não impede. O efeito aparece na listagem, que troca o nome por "Desconhecido" (src/models/pedido_model.py:63).
Impact: O histórico de vendas perde a referência ao produto. No teste, `DELETE /produtos/1` de um produto já vendido respondeu 200 e deixou 1 item órfão.
Recommendation: (a) bloquear a exclusão de produto com itens de pedido, com checagem e `DELETE` na mesma instrução (`AND NOT EXISTS (...)`); (b) responder 409 por um `ConflictError` de domínio; (c) manter 200 para produto sem pedidos e 404 para inexistente; (d) na criação do pedido, manter a baixa condicional, que desfaz tudo se o produto sumir antes da gravação (playbook T10b).

### 4. [MEDIUM] AP09 — Service administrativo acoplado ao SQLite
File: src/services/admin_service.py:2, src/services/admin_service.py:4, src/services/admin_service.py:22, src/services/admin_service.py:36-39, src/services/admin_service.py:50-57, src/controllers/admin_controller.py:1, src/controllers/admin_controller.py:27
Evidence: `conn = database.connect_readonly(self.settings.DATABASE_PATH)`, `db.execute(f"DELETE FROM {tabela}")`, `except sqlite3.Error:`
Description: O service abre conexão e executa SQL direto, e o controller conhece a exceção do driver. Nos outros fluxos, esse trabalho fica nos models. Os nomes de tabela interpolados vêm de uma tupla fixa, portanto não há SQL injection. Severidade ajustada de HIGH para MEDIUM: é um caso isolado e o restante da app usa injeção de dependência.
Impact: Não dá para testar o service com um fake, e trocar o banco exige mexer em três camadas.
Recommendation: Mover ping, reset e consulta somente leitura para um `AdminModel` injetado em `create_app()`, que traduz `sqlite3.Error` para erro de domínio (playbook T3 + T7).

### 5. [MEDIUM] AP10 — Cancelamento de pedido não devolve o estoque
File: src/models/pedido_model.py:69-74, src/services/pedido_service.py:76-81, src/services/notification_service.py:17-18
Evidence: `logger.info("pedido %s cancelado, devolver estoque", pedido_id)`
Description: A criação do pedido baixa o estoque, mas o cancelamento só troca o status e registra no log que o estoque deveria voltar. Severidade ajustada de HIGH para MEDIUM: não há escrita parcial nem referência quebrada, falta uma regra de negócio.
Impact: O estoque fica menor que o real a cada cancelamento. No teste, o produto continuou com 0 unidades depois de cancelado o pedido de 10.
Recommendation: (a) devolver as quantidades na mesma transação que muda o status, só na transição para `cancelado`, para não devolver duas vezes; (b) recusar a saída de `cancelado` para outro status (playbook T10a).

### 6. [MEDIUM] AP10 — E-mail único não garantido pelo banco; seed duplica contas
File: src/database.py:18-25, src/database.py:88-99, src/services/usuario_service.py:41-43
Evidence: `if conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0] == 0:` seguido do `INSERT` em `usuarios`
Description: O seed de usuários depende só de `produtos` estar vazia. A unicidade do e-mail é uma consulta seguida de `INSERT`, sem `UNIQUE` no schema, então dois cadastros simultâneos podem passar. Severidade ajustada de HIGH para MEDIUM: depende de catálogo vazio no boot ou de concorrência.
Impact: Contas duplicadas, inclusive a de admin. No teste, com o catálogo vazio, um novo boot deixou 2 contas para cada e-mail do seed.
Recommendation: (a) checar cada tabela separadamente no seed; (b) criar índice único em `lower(email)`, tratando antes bancos que já tenham duplicatas; (c) traduzir `IntegrityError` para "Email já cadastrado" (playbook T10a + T15).

### 7. [MEDIUM] AP15 — Entradas inválidas causam 500 ou são gravadas
File: src/controllers/pedido_controller.py:11-14, src/controllers/pedido_controller.py:24-25, src/controllers/usuario_controller.py:17-20, src/controllers/usuario_controller.py:24-25, src/controllers/admin_controller.py:35-36, src/services/produto_service.py:5-6, src/services/produto_service.py:42-64, src/services/pedido_service.py:14-15
Evidence: `dados = request.get_json(silent=True) or {}` seguido de `dados.get(...)`; `isinstance(valor, (int, float)) and not isinstance(valor, bool)`
Description: Nenhuma rota confere se o corpo JSON é um objeto: uma lista como `[1]` dá 500 em `/login`, `/usuarios`, `/pedidos`, `/pedidos/<id>/status` e `/admin/query`, e `["nome","preco","estoque"]` dá 500 em `/produtos`. Também dão 500: `descricao` como lista, estoque ou id de URL acima de 64 bits e `usuario_id` igual a `"²"` (passa em `isdigit()`, falha em `int()`). Estoque `1.5` é aceito, e preço `NaN` é gravado como `NULL`.
Impact: Erros do cliente aparecem como falha do servidor, e um produto com preço `NULL` derruba com 500 todo pedido que o inclua.
Recommendation: (a) um leitor único de corpo JSON que exige objeto; (b) preço finito, estoque inteiro e dentro do limite do SQLite, descrição texto; (c) `isdecimal()` e limite de 64 bits nos ids (playbook T15).

### 8. [MEDIUM] AP16 — Formatos de erro diferentes e tratamento fora do handler central
File: src/middlewares/error_handler.py:18-19, src/controllers/admin_controller.py:25-28, src/controllers/admin_controller.py:37-38, src/middlewares/auth.py:23-24
Evidence: `if isinstance(err, HTTPException): return err`
Description: Rota inexistente (404) e método não permitido (405) respondem HTML, enquanto os erros da aplicação respondem `{"erro": ...}`. O health check, a query vazia e o 403 montam a resposta de erro à mão, embora existam exceções de domínio e handler central.
Impact: O cliente da API precisa tratar dois formatos, e mudar o formato de erro exige editar vários arquivos.
Recommendation: (a) converter `HTTPException` em `{"erro": ...}` mantendo o status; (b) usar `ValidationError` na query vazia e um `ForbiddenError` no middleware de admin (playbook T6).

### 9. [LOW] AP19 — Status de pedido como literal na notificação
File: src/services/notification_service.py:15, src/services/notification_service.py:17
Evidence: `if status == "aprovado":`, `elif status == "cancelado":`
Description: O service repete valores que já existem como `STATUS_APROVADO` e `STATUS_CANCELADO` em src/models/domain.py:10-11.
Impact: Renomear um status faria a notificação parar sem erro.
Recommendation: Usar as constantes do módulo de domínio (playbook T13).

### 10. [LOW] AP20 — Parâmetro `id` esconde a função nativa
File: src/controllers/produto_controller.py:22, src/controllers/produto_controller.py:39, src/controllers/produto_controller.py:43, src/controllers/usuario_controller.py:13
Evidence: `def buscar_por_id(self, id):`
Description: O nome esconde `id()` do Python e destoa de `pedido_id` e `usuario_id`, usados no controller de pedidos.
Impact: Só legibilidade e consistência.
Recommendation: Renomear para `produto_id` e `usuario_id` nos controllers e nos parâmetros de rota correspondentes (src/views/routes.py:23, 25, 26 e 29); a URL não muda.

## Deprecated APIs
Nenhuma encontrada para Python 3.12 / Flask 3.1.1 / flask-cors 5.0.1. Verificados: `datetime.utcnow`, `before_first_request`, `json_encoder`, `attachment_filename` e adaptadores padrão de `datetime` do sqlite3 (a app não passa `datetime` como parâmetro).

## Endpoint inventory (contrato a preservar)
| Method | Route | Handler |
|---|---|---|
| GET | / | src/controllers/admin_controller.py:10 |
| GET | /health | src/controllers/admin_controller.py:24 |
| GET | /produtos | src/controllers/produto_controller.py:19 |
| GET | /produtos/busca | src/controllers/produto_controller.py:25 |
| GET | /produtos/<id> | src/controllers/produto_controller.py:22 |
| POST | /produtos (admin) | src/controllers/produto_controller.py:35 |
| PUT | /produtos/<id> (admin) | src/controllers/produto_controller.py:39 |
| DELETE | /produtos/<id> (admin) | src/controllers/produto_controller.py:43 |
| GET | /usuarios (admin) | src/controllers/usuario_controller.py:10 |
| GET | /usuarios/<id> (admin) | src/controllers/usuario_controller.py:13 |
| POST | /usuarios | src/controllers/usuario_controller.py:16 |
| POST | /login | src/controllers/usuario_controller.py:23 |
| POST | /pedidos | src/controllers/pedido_controller.py:10 |
| GET | /pedidos (admin) | src/controllers/pedido_controller.py:17 |
| GET | /pedidos/usuario/<usuario_id> (admin) | src/controllers/pedido_controller.py:20 |
| PUT | /pedidos/<pedido_id>/status (admin) | src/controllers/pedido_controller.py:23 |
| GET | /relatorios/vendas (admin) | src/controllers/pedido_controller.py:28 |
| POST | /admin/reset-db (admin) | src/controllers/admin_controller.py:30 |
| POST | /admin/query (admin) | src/controllers/admin_controller.py:34 |

Total: 10 findings
================================
Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
