================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python 3.12 (.venv/pyvenv.cfg: version = 3.12.10; não declarada no projeto)
Framework:     Flask 3.0.0 + Flask-SQLAlchemy 3.1.1 (SQLAlchemy 2.1.9 resolvido no .venv)
Dependencies:  flask-cors 4.0.0, python-dotenv 1.0.0 (requirements.txt)
Domain:        Gerenciador de tarefas (tasks, users, categories, relatórios de produtividade)
Architecture:  Em camadas (MVC) — config/settings.py, models/, services/, controllers/ finos, routes/ só com add_url_rule, middlewares/error_handler.py e create_app() em app.py:24-47; falta a camada de autorização (não há middlewares/auth)
Entry point:   app.py (python seed.py && python app.py, porta 5000 por padrão, configurável via PORT)
Source files:  31 files analyzed | ~1200 lines of code
DB tables:     users, tasks, categories (SQLite via SQLAlchemy, DATABASE_URL padrão sqlite:///tasks.db em instance/)
Endpoints:     22 (7 tasks, 6 users + /login, 4 categories, 2 reports, /health, /) — ver inventário
================================

================================
ARCHITECTURE AUDIT REPORT
================================
Project: task-manager-api
Stack:   Python 3.12 + Flask 3.0.0 (Flask-SQLAlchemy 3.1.1 / SQLAlchemy 2.1.9)
Files:   31 analyzed | ~1200 lines of code
Date:    2026-12-16

## Summary
CRITICAL: 1 | HIGH: 1 | MEDIUM: 3 | LOW: 3

| # | Severity | ID | Finding | Location |
|---|---|---|---|---|
| 1 | CRITICAL | AP04 | Gestão de contas sem autorização (criar admin, promover, alterar e apagar contas) e token de login falso | services/user_service.py:64, services/user_service.py:77-80, services/user_service.py:87-113, services/user_service.py:115-121, services/user_service.py:140-145, controllers/user_controller.py:14-22, routes/user_routes.py:8-10 |
| 2 | HIGH | AP11 | CORS liberado para qualquer origem por padrão | config/settings.py:25, app.py:30 |
| 3 | MEDIUM | AP14 | Validação e serialização duplicadas | services/user_service.py:73-74, services/user_service.py:101-103, services/task_service.py:105-108, services/task_service.py:140-147, services/user_service.py:46-58, services/report_service.py:93-96 |
| 4 | MEDIUM | AP15 | Validação de entrada ausente no update de usuário e na categoria (500 em vez de 400) | services/user_service.py:92-93, services/user_service.py:109-110, services/category_service.py:35-36, services/category_service.py:49-50 |
| 5 | MEDIUM | AP17 | Uso de APIs deprecated (Legacy Query API no seed) | ver seção Deprecated APIs |
| 6 | LOW | AP19 | Números e strings mágicos | models/task.py:12-13, models/user.py:20, models/user.py:48, models/category.py:11, services/report_service.py:40, services/report_service.py:73, services/user_service.py:74, services/task_service.py:39 |
| 7 | LOW | AP20 | Nomes ruins / abreviações | routes/task_routes.py:4, routes/user_routes.py:4, routes/category_routes.py:4, routes/report_routes.py:4, app.py:52, seed.py:21-66, seed.py:83-95 |
| 8 | LOW | AP21 | Código morto e estado em memória sem uso | services/notification_service.py:15, services/notification_service.py:42-47, services/notification_service.py:49-55, models/user.py:47-48 |

## Findings

### 1. [CRITICAL] AP04 — Gestão de contas sem autorização e token de login falso
File: services/user_service.py:64, services/user_service.py:77-80, services/user_service.py:87-113, services/user_service.py:115-121, services/user_service.py:140-145, controllers/user_controller.py:14-22, routes/user_routes.py:8-10
Evidence: `role = data.get('role', DEFAULT_ROLE)` + `User(name=name, email=email, role=role)` em `POST /users`; `user.role = data['role']` / `user.active = data['active']` em `PUT /users/<id>`; `bp.add_url_rule('/users/<int:user_id>', 'delete_user', c.delete, methods=['DELETE'])`; `'token': 'fake-jwt-token-' + str(user.id)` (com `# TODO: trocar por JWT de verdade`)
Description: A refatoração anterior só validou o *valor* de `role` (`role not in VALID_ROLES`), sem checar quem está pedindo. Qualquer cliente anônimo cria usuário com `role: "admin"`, promove ou desativa qualquer conta, troca e-mail e senha de outro usuário (tomada de conta) e apaga contas com todas as suas tasks via `DELETE /users/<id>`. Nenhuma rota exige credencial; o token devolvido pelo login é previsível (`fake-jwt-token-<id>`) e nunca é validado.
Impact: Escalada de privilégio trivial, tomada de contas de terceiros e destruição de dados por qualquer pessoa na rede; o token falso dá a impressão de que existe autenticação.
Recommendation: T6b completo — (a) `middlewares/auth.py` com `ADMIN_TOKEN` vindo de config/env, comparação em tempo constante e acesso negado quando não configurado; (b) `role` diferente de `user` na criação e qualquer alteração de `role`/`active` só por admin, `DELETE /users/<id>` com `admin_required`; alteração de nome/e-mail/senha só pelo próprio usuário autenticado ou por admin — trocar o token falso por token assinado com a `SECRET_KEY` (`itsdangerous`, já dependência do Flask), mantendo a chave `token` no JSON do login. (c) não se aplica (não há console SQL). (playbook T6b)

### 2. [HIGH] AP11 — CORS liberado para qualquer origem por padrão
File: config/settings.py:25, app.py:30
Evidence: `self.CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*")` → `CORS(app, origins=settings.CORS_ORIGINS)`
Description: Sem configuração explícita, a API responde com `Access-Control-Allow-Origin: *`, liberando qualquer site a chamar as rotas de escrita (criar/editar/apagar tasks, usuários e categorias) a partir do navegador da vítima.
Impact: O padrão inseguro vale em qualquer ambiente em que a variável for esquecida; combinado com rotas de escrita, qualquer página na internet aciona a API.
Recommendation: Padrão seguro: sem `CORS_ORIGINS` não habilitar CORS; liberar só as origens listadas na variável (playbook T1).

### 3. [MEDIUM] AP14 — Validação e serialização duplicadas
File: services/user_service.py:73-74, services/user_service.py:101-103, services/task_service.py:105-108, services/task_service.py:140-147, services/user_service.py:46-58, services/report_service.py:93-96
Evidence: `if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH` repetido em `create` e `update`; `parse_date(..., DATE_FORMAT)` + `raise ValidationError(...)` repetido em `create` e `update` de task; `stats = {'done': 0, 'pending': 0, 'in_progress': 0, 'cancelled': 0}` recontando status em Python
Description: A mesma regra de senha e o mesmo parse de data aparecem em dois lugares com mensagens diferentes; `tasks_summary` monta à mão um dicionário que repete campos de `Task.to_dict()`; `user_report` reimplementa a contagem por status com uma lista literal de status em vez de reaproveitar `VALID_STATUSES`.
Impact: Uma mudança de regra (tamanho de senha, formato de data, novo status) precisa ser feita em vários pontos e é fácil esquecer um.
Recommendation: Validadores compartilhados parametrizados pela mensagem (mantendo as mensagens do contrato) e contagem derivada de `VALID_STATUSES` (playbook T4/T14 + T13).

### 4. [MEDIUM] AP15 — Validação de entrada ausente no update de usuário e na categoria
File: services/user_service.py:92-93, services/user_service.py:109-110, services/category_service.py:35-36, services/category_service.py:49-50
Evidence: `if 'name' in data: user.name = data['name']`; `if 'active' in data: user.active = data['active']`; `if 'name' in data: category.name = data['name']`
Description: `name: null` cai na restrição NOT NULL e `active: "x"` não é booleano: os dois só estouram no commit e viram 500 "Erro ao atualizar". Na categoria, `name` não tem checagem de tipo na criação e aceita vazio/`null` no update.
Impact: Erro do cliente vira 500 (com rollback e stack trace no log), e dados inválidos podem ser gravados (nome de categoria vazio).
Recommendation: Validar tipo e obrigatoriedade na borda do service e devolver 400 com mensagem previsível (playbook T15).

### 5. [MEDIUM] AP17 — Uso de APIs deprecated
File: seed.py:16-18, seed.py:99-101
Evidence: `Task.query.delete()`, `User.query.count()`
Description: O seed ainda usa a Legacy Query API (`Model.query`), marcada como legado no SQLAlchemy 2.x, enquanto o resto do código já usa `db.session.execute(db.select(...))`.
Impact: Dois estilos de acesso a dados no mesmo projeto; a API legada pode ser removida em versões futuras.
Recommendation: `db.session.execute(db.delete(Model))` e `db.session.scalar(db.select(func.count()).select_from(Model))` (playbook T11).

### 6. [LOW] AP19 — Números e strings mágicos
File: models/task.py:12-13, models/user.py:20, models/user.py:48, models/category.py:11, services/report_service.py:40, services/report_service.py:73, services/user_service.py:74, services/task_service.py:39
Evidence: `default='pending'`, `default=3`, `default='user'`, `default='#000000'`, `self.role == 'admin'`, `Task.status == 'done'`, `'Senha deve ter no mínimo 4 caracteres'`, `'Prioridade deve ser entre 1 e 5'`
Description: Os defaults das colunas e alguns literais repetem valores que já existem em `models/constants.py` (`DEFAULT_STATUS`, `DEFAULT_PRIORITY`, `DEFAULT_ROLE`, `DEFAULT_COLOR`, `MIN_PASSWORD_LENGTH`, `MIN/MAX_PRIORITY`).
Impact: Mudar uma constante não muda o default do banco nem a mensagem de erro.
Recommendation: Usar as constantes nomeadas, montando as mensagens a partir delas (playbook T13).

### 7. [LOW] AP20 — Nomes ruins / abreviações
File: routes/task_routes.py:4, routes/user_routes.py:4, routes/category_routes.py:4, routes/report_routes.py:4, app.py:52, seed.py:21-66, seed.py:83-95
Evidence: `def build_task_bp(c):`, `s = application.extensions['settings']`, `u1`, `c1`, `td`, `t`
Description: Parâmetros e variáveis de uma letra escondem o que representam (controller, settings, usuário, categoria, task).
Impact: Leitura mais lenta, principalmente no seed, que repete o mesmo bloco para cada entidade.
Recommendation: Renomear internamente (`controller`, `settings`, listas de dados no seed) sem alterar o contrato HTTP.

### 8. [LOW] AP21 — Código morto e estado em memória sem uso
File: services/notification_service.py:15, services/notification_service.py:42-47, services/notification_service.py:49-55, models/user.py:47-48
Evidence: `self.notifications = []` + `self.notifications.append({...})` a cada task atribuída; `notify_task_overdue` e `get_notifications` nunca chamados; `User.is_admin()` nunca chamado
Description: O serviço de notificação guarda todas as notificações numa lista em memória que só seria lida por `get_notifications`, que ninguém chama; `notify_task_overdue` e `User.is_admin` também não têm chamadas.
Impact: Lista cresce sem limite enquanto o processo vive (vazamento de memória) e código sem uso confunde quem mantém.
Recommendation: Remover a lista e os métodos sem chamada.

## Deprecated APIs
| API | Location | Modern replacement |
|---|---|---|
| `Model.query.delete()` (Legacy Query API) | seed.py:16-18 | `db.session.execute(db.delete(Model))` |
| `Model.query.count()` (Legacy Query API) | seed.py:99-101 | `db.session.scalar(db.select(func.count()).select_from(Model))` |

`datetime.utcnow()`, `Query.get()` e `before_first_request`: nenhuma ocorrência (`utils/helpers.py:7-12` já usa `datetime.now(timezone.utc)`).

## Endpoint inventory (contrato a preservar)
| Method | Route | Handler |
|---|---|---|
| GET | / | routes/report_routes.py:6 → controllers/report_controller.py:20 |
| GET | /health | routes/report_routes.py:7 → controllers/report_controller.py:17 |
| GET | /reports/summary | routes/report_routes.py:8 → controllers/report_controller.py:11 |
| GET | /reports/user/<id> | routes/report_routes.py:9 → controllers/report_controller.py:14 |
| GET | /tasks | routes/task_routes.py:6 → controllers/task_controller.py:20 |
| GET | /tasks/<id> | routes/task_routes.py:7 → controllers/task_controller.py:23 |
| POST | /tasks | routes/task_routes.py:8 → controllers/task_controller.py:26 |
| PUT | /tasks/<id> | routes/task_routes.py:9 → controllers/task_controller.py:29 |
| DELETE | /tasks/<id> | routes/task_routes.py:10 → controllers/task_controller.py:32 |
| GET | /tasks/search | routes/task_routes.py:11 → controllers/task_controller.py:36 |
| GET | /tasks/stats | routes/task_routes.py:12 → controllers/task_controller.py:45 |
| GET | /users | routes/user_routes.py:6 → controllers/user_controller.py:8 |
| GET | /users/<id> | routes/user_routes.py:7 → controllers/user_controller.py:11 |
| POST | /users | routes/user_routes.py:8 → controllers/user_controller.py:14 |
| PUT | /users/<id> | routes/user_routes.py:9 → controllers/user_controller.py:17 |
| DELETE | /users/<id> | routes/user_routes.py:10 → controllers/user_controller.py:20 |
| GET | /users/<id>/tasks | routes/user_routes.py:11 → controllers/user_controller.py:24 |
| POST | /login | routes/user_routes.py:12 → controllers/user_controller.py:27 |
| GET | /categories | routes/category_routes.py:6 → controllers/category_controller.py:8 |
| POST | /categories | routes/category_routes.py:7 → controllers/category_controller.py:11 |
| PUT | /categories/<id> | routes/category_routes.py:8 → controllers/category_controller.py:14 |
| DELETE | /categories/<id> | routes/category_routes.py:9 → controllers/category_controller.py:17 |

Total: 8 findings
================================
Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
