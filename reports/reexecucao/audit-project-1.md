```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python 3.12 (interpretador local/.venv 3.12.10; o projeto não declara versão)
Framework:     Flask 3.1.1 (requirements.txt; Werkzeug 3.1.9 resolvido na .venv)
Dependencies:  flask==3.1.1, flask-cors==5.0.1, sqlite3 (stdlib), werkzeug.security (hash de senha)
Domain:        E-commerce / loja virtual (produtos, usuários, pedidos, itens de pedido, relatório de vendas)
Architecture:  Em camadas (MVC) com falhas de autorização — config/, models/, services/, controllers/, views/routes.py, middlewares/ e create_app() em src/app.py; o problema restante é de segurança, não de camadas
Entry point:   app.py (python app.py, porta 5000 por padrão via PORT, host 127.0.0.1 via HOST)
Source files:  28 files analyzed (7 __init__.py vazios) | ~874 lines of code
DB tables:     produtos, usuarios, pedidos, itens_pedido (SQLite, loja.db; schema + seed em src/database.py no boot)
Endpoints:     19 (/, health, produtos x6, usuarios x3, login, pedidos x4, relatorios/vendas, admin/reset-db, admin/query)
================================
```

```
================================
ARCHITECTURE AUDIT REPORT
================================
Project: code-smells-project
Stack:   Python 3.12 + Flask 3.1.1
Files:   28 analyzed | ~874 lines of code
Date:    2026-12-16
```

## Summary
CRITICAL: 3 | HIGH: 2 | MEDIUM: 2 | LOW: 3

| # | Severity | ID | Finding | Location |
|---|---|---|---|---|
| 1 | CRITICAL | AP01 | Senhas fixas no seed de usuários | src/database.py:54-59, src/database.py:79-82 |
| 2 | CRITICAL | AP04 | Console SQL aceita escrita mesmo atrás de token | src/services/admin_service.py:37-45, src/controllers/admin_controller.py:37-49, src/views/routes.py:32 |
| 3 | CRITICAL | AP04 | Relatório financeiro, dados de todos os clientes e operações de backoffice sem autorização | src/views/routes.py:15-17, src/views/routes.py:19-20, src/views/routes.py:25-27, src/views/routes.py:29 |
| 4 | HIGH | AP06 | Health check e console SQL expõem detalhes internos | src/services/admin_service.py:25-27, src/controllers/admin_controller.py:45-46 |
| 5 | HIGH | AP11 | CORS liberado para qualquer origem por padrão | src/config/settings.py:22, src/app.py:37 |
| 6 | MEDIUM | AP13 | Consulta por item na criação de pedido | src/services/pedido_service.py:20-37, src/services/pedido_service.py:42 |
| 7 | MEDIUM | AP15 | Validação de entrada ausente ou inconsistente | src/services/usuario_service.py:24-29, src/services/usuario_service.py:31-33, src/models/usuario_model.py:18-19, src/services/pedido_service.py:13-14, src/services/pedido_service.py:21-27, src/services/pedido_service.py:50-54, src/middlewares/auth.py:17 |
| 8 | LOW | AP19 | Strings mágicas de status e tipo | src/models/pedido_model.py:19, src/models/pedido_model.py:75-77, src/models/usuario_model.py:25 |
| 9 | LOW | AP20 | Nomes de uma letra | src/views/routes.py:4, src/services/pedido_service.py:41, src/services/pedido_service.py:57, src/models/pedido_model.py:27, src/models/pedido_model.py:57 |
| 10 | LOW | AP21 | Constante de domínio definida e não usada | src/models/domain.py:10 |

## Findings

### 1. [CRITICAL] AP01 — Senhas fixas no seed de usuários
File: src/database.py:54-59, src/database.py:79-82
Evidence: `("Admin", "admin@loja.com", "admin123", "admin")`, `("João Silva", "joao@email.com", "123456", "cliente")`
Description: O seed grava hash, mas das senhas literais que estão no código. Toda instalação nova sobe com a conta admin `admin@loja.com` / `admin123` e dois clientes com senhas públicas.
Impact: Quem lê o repositório entra como admin (ou como cliente) em qualquer ambiente que tenha rodado o seed; o hash não protege uma senha que está no git.
Recommendation: Senhas do seed vindas de variável de ambiente, sem valor padrão no código; sem a variável, a conta é criada sem senha utilizável (login impossível) (playbook T1 + T9: "nunca aceite senha padrão fixa").

### 2. [CRITICAL] AP04 — Console SQL aceita escrita mesmo atrás de token
File: src/services/admin_service.py:37-45, src/controllers/admin_controller.py:37-49, src/views/routes.py:32
Evidence: `cur = db.execute(sql)` ... `if sql.strip().upper().startswith("SELECT"): ...` / `db.commit()`
Description: `POST /admin/query` exige `X-Admin-Token`, mas executa qualquer instrução recebida no body (`UPDATE`, `DELETE`, `DROP`) na conexão de escrita e faz `commit`. O catálogo trata console SQL com escrita como CRITICAL mesmo com token; a auditoria anterior já recomendava limitar a SELECT ou remover.
Impact: Um token vazado (ou um admin descuidado) zera preços, apaga pedidos ou derruba tabelas com uma requisição, sem trilha além de uma linha de log.
Recommendation: Console somente leitura: uma única instrução `SELECT`/`WITH`, executada numa conexão SQLite aberta em `mode=ro`; erro do banco vira 400 genérico (playbook T6b-c).

### 3. [CRITICAL] AP04 — Relatório financeiro, dados de todos os clientes e operações de backoffice sem autorização
File: src/views/routes.py:15-17, src/views/routes.py:19-20, src/views/routes.py:25-27, src/views/routes.py:29
Evidence: `rule("/relatorios/vendas", "relatorio_vendas", c.pedidos.relatorio_vendas, methods=["GET"])` e `rule("/usuarios", "listar_usuarios", c.usuarios.listar, methods=["GET"])` sem `admin_required` (só os handlers de `/admin/*` recebem o decorator, em src/controllers/admin_controller.py:32 e :37)
Description: Sem nenhuma credencial, qualquer cliente: lê o faturamento da loja (`GET /relatorios/vendas`); lista nome e e-mail de todos os clientes (`GET /usuarios`, `GET /usuarios/<id>` por enumeração); lista os pedidos de todos os clientes (`GET /pedidos`, `GET /pedidos/usuario/<id>`); muda o status de qualquer pedido (`PUT /pedidos/<id>/status`, ex.: marcar como "entregue"); cria, altera preço e apaga produtos (`POST/PUT/DELETE /produtos`). A API não tem sessão de usuário, então não há como restringir essas rotas ao "próprio" cliente.
Impact: Vazamento de dados pessoais e financeiros e alteração do catálogo/pedidos por qualquer pessoa na rede.
Recommendation: Aplicar o middleware de admin (token de config, negado por padrão) nas rotas de relatório, listagem/consulta de clientes e pedidos e nas escritas de catálogo/status; ficam públicos só catálogo (leitura), cadastro, login e criação de pedido (playbook T6b-a).

### 4. [HIGH] AP06 — Health check e console SQL expõem detalhes internos
File: src/services/admin_service.py:25-27, src/controllers/admin_controller.py:45-46
Evidence: `"db_path": self.settings.DATABASE_PATH, "debug": self.settings.DEBUG` no `/health` público; `return jsonify({"erro": str(e)}), 500`
Description: O health check, aberto, devolve o caminho do arquivo do banco e se o modo debug está ligado. O console SQL devolve a mensagem crua do SQLite ao cliente. Não há segredo nem senha (por isso HIGH e não CRITICAL).
Impact: Facilita reconhecimento (onde está o banco, se o debugger do Werkzeug está exposto) e revela estrutura de tabelas pelas mensagens de erro.
Recommendation: Health check só com status, contagens, versão e ambiente; erro de banco vira mensagem genérica com detalhe só no log (playbook T14 + T6).

### 5. [HIGH] AP11 — CORS liberado para qualquer origem por padrão
File: src/config/settings.py:22, src/app.py:37
Evidence: `self.CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*")` e `CORS(app, origins=settings.CORS_ORIGINS)`
Description: A origem já vem de variável de ambiente, mas o padrão é `*`, ou seja, sem configurar nada qualquer site pode chamar a API pelo navegador do visitante.
Impact: Em uma API com rotas de admin e dados de clientes, o padrão inseguro é o que vai para produção quando ninguém lembra de configurar.
Recommendation: Padrão seguro: sem `CORS_ORIGINS` definido, CORS desligado; origens liberadas por lista explícita separada por vírgula (playbook T1).

### 6. [MEDIUM] AP13 — Consulta por item na criação de pedido
File: src/services/pedido_service.py:20-37, src/services/pedido_service.py:42
Evidence: `produto = self.produtos.buscar_por_id(item["produto_id"])` dentro de `for item in itens:`
Description: A criação do pedido faz uma ida ao banco por item para ler o produto e, no conflito de estoque, mais uma para pegar o nome.
Impact: Pedido com N itens custa N+1 consultas; cresce com o tamanho do carrinho.
Recommendation: Buscar todos os produtos do pedido em uma consulta `WHERE id IN (...)` e reaproveitar o mapa no erro de estoque (playbook T8).

### 7. [MEDIUM] AP15 — Validação de entrada ausente ou inconsistente
File: src/services/usuario_service.py:24-29, src/services/usuario_service.py:31-33, src/models/usuario_model.py:18-19, src/services/pedido_service.py:13-14, src/services/pedido_service.py:21-27, src/services/pedido_service.py:50-54, src/middlewares/auth.py:17
Evidence: `if not nome or not email or not senha:` seguido de `generate_password_hash(senha)`; comentário `# o schema não tem UNIQUE em email, então pode vir mais de um`; `self.pedidos.atualizar_status(pedido_id, status)` sem checar se o pedido existe
Description: Cadastro não checa tipo (senha numérica → `TypeError` → 500), formato de e-mail nem duplicidade (dá para criar várias contas com o mesmo e-mail); login com senha não-texto também cai em 500. Pedido aceita `usuario_id` inexistente ou de qualquer tipo e `produto_id` não escalar (lista → erro de bind → 500); `PUT /pedidos/<id>/status` de pedido inexistente responde 200 "Status atualizado". O header `X-Admin-Token` com caractere não-ASCII faz `hmac.compare_digest` levantar `TypeError` (500). Observação: como a API não tem sessão, o `usuario_id` do pedido não pode ser vinculado a quem chama; isso depende de introduzir login com token (decisão de produto) e fica fora desta validação.
Impact: Erros 500 em vez de 400, contas duplicadas por e-mail, pedidos órfãos de usuário e respostas de sucesso para operações que não aconteceram.
Recommendation: Validação na borda com mensagens previsíveis: tipos texto, formato e unicidade de e-mail, `usuario_id`/`produto_id` existentes, 404 para pedido inexistente, comparação do token em bytes (playbook T15).

### 8. [LOW] AP19 — Strings mágicas de status e tipo
File: src/models/pedido_model.py:19, src/models/pedido_model.py:75-77, src/models/usuario_model.py:25
Evidence: `VALUES (?, 'pendente', ?)`, `SUM(status = 'aprovado')`, `def criar(self, nome, email, senha_hash, tipo="cliente")`
Description: O model repete como literais os status e o tipo de usuário que já existem em `src/models/domain.py`.
Impact: Renomear um status exige caçar literais em SQL; risco de divergência com `STATUS_PEDIDO`.
Recommendation: Usar `domain.STATUS_INICIAL`, `domain.TIPO_USUARIO_PADRAO` e passar os status do relatório como parâmetros (playbook T13).

### 9. [LOW] AP20 — Nomes de uma letra
File: src/views/routes.py:4, src/services/pedido_service.py:41, src/services/pedido_service.py:57, src/models/pedido_model.py:27, src/models/pedido_model.py:57
Evidence: `def register_routes(app, c):`, `r = self.pedidos.resumo_vendas()`, `for i in itens:`
Description: Parâmetros e variáveis de uma letra em funções com mais de um laço/objeto.
Impact: Leitura mais lenta; `i` costuma indicar índice e aqui é um item de pedido.
Recommendation: Renomear para `controllers`, `resumo`, `item`, `erro` (sem mudar campos do contrato).

### 10. [LOW] AP21 — Constante de domínio definida e não usada
File: src/models/domain.py:10
Evidence: `STATUS_INICIAL = "pendente"`
Description: A constante existe, mas o model grava o literal `'pendente'` (ver finding 8).
Impact: Código morto que dá falsa impressão de ponto único de verdade.
Recommendation: Passar a usá-la no `INSERT` de pedidos.

## Deprecated APIs
Nenhuma encontrada para Python 3.12 / Flask 3.1.1 / flask-cors 5.0.1. Verificados: `datetime.utcnow`, `before_first_request`, `json_encoder`, `attachment_filename`, adaptadores padrão de `datetime` do sqlite3 (a app não usa `detect_types` nem passa `datetime` como parâmetro).

## Endpoint inventory (contrato a preservar)
| Method | Route | Handler |
|---|---|---|
| GET | / | src/views/routes.py:9 → src/controllers/admin_controller.py:12 |
| GET | /health | src/views/routes.py:10 → src/controllers/admin_controller.py:26 |
| GET | /produtos | src/views/routes.py:12 → src/controllers/produto_controller.py:19 |
| GET | /produtos/busca | src/views/routes.py:13 → src/controllers/produto_controller.py:25 |
| GET | /produtos/<id> | src/views/routes.py:14 → src/controllers/produto_controller.py:22 |
| POST | /produtos | src/views/routes.py:15 → src/controllers/produto_controller.py:35 |
| PUT | /produtos/<id> | src/views/routes.py:16 → src/controllers/produto_controller.py:39 |
| DELETE | /produtos/<id> | src/views/routes.py:17 → src/controllers/produto_controller.py:43 |
| GET | /usuarios | src/views/routes.py:19 → src/controllers/usuario_controller.py:10 |
| GET | /usuarios/<id> | src/views/routes.py:20 → src/controllers/usuario_controller.py:13 |
| POST | /usuarios | src/views/routes.py:21 → src/controllers/usuario_controller.py:16 |
| POST | /login | src/views/routes.py:22 → src/controllers/usuario_controller.py:23 |
| POST | /pedidos | src/views/routes.py:24 → src/controllers/pedido_controller.py:10 |
| GET | /pedidos | src/views/routes.py:25 → src/controllers/pedido_controller.py:17 |
| GET | /pedidos/usuario/<usuario_id> | src/views/routes.py:26 → src/controllers/pedido_controller.py:20 |
| PUT | /pedidos/<pedido_id>/status | src/views/routes.py:27 → src/controllers/pedido_controller.py:23 |
| GET | /relatorios/vendas | src/views/routes.py:29 → src/controllers/pedido_controller.py:28 |
| POST | /admin/reset-db | src/views/routes.py:31 → src/controllers/admin_controller.py:33 |
| POST | /admin/query | src/views/routes.py:32 → src/controllers/admin_controller.py:38 |

Total: 10 findings
================================
Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
