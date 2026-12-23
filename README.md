# Skill `refactor-arch` — auditoria e refatoração arquitetural

Skill do Claude Code que analisa um projeto backend, audita anti-patterns com arquivo e linha, gera um relatório e, depois de confirmação, refatora o projeto para MVC validando que a API continua respondendo igual.

- Skill: `code-smells-project/.claude/skills/refactor-arch/` (cópias idênticas em `ecommerce-api-legacy/` e `task-manager-api/`)
- Relatórios da Fase 2: `reports/audit-project-1.md`, `reports/audit-project-2.md`, `reports/audit-project-3.md`
- Evidência de validação (respostas antes/depois e diffs): `reports/validation/`
- Smoke test usado na validação: `scripts/smoke_test.py`

O enunciado original do desafio está no repositório base: https://github.com/devfullcycle/mba-ia-refactor-projects-skill

---

## A) Análise manual

Feita lendo o código original antes de escrever a skill. Linhas referem-se aos arquivos **originais** (commit inicial).

### Projeto 1 — code-smells-project (Python/Flask, e-commerce)

| # | Severidade | Problema | Local | Justificativa |
|---|---|---|---|---|
| 1 | CRITICAL | SQL Injection em quase todas as queries | models.py:28, 47-50, 57-61, 109-111, 126-129, 280, 289-297 | Concatenação de dados do request. Testei: `{"email": "admin@loja.com' --", "senha": "x"}` em `/login` entrava como admin (status 200 na baseline) |
| 2 | CRITICAL | Console SQL e reset do banco abertos | app.py:47-57, app.py:59-78 | `/admin/query` executa qualquer SQL do body e `/admin/reset-db` apaga tudo, sem autenticação |
| 3 | CRITICAL | Segredo hardcoded e exposto | app.py:7, controllers.py:285-289 | `SECRET_KEY` literal e devolvida pelo `/health` junto com `debug` e `db_path` |
| 4 | CRITICAL | Senha em texto puro e devolvida pela API | database.py:75-79, models.py:126-129, models.py:83, models.py:99 | Seed e cadastro gravam a senha como veio; `GET /usuarios` lista as senhas |
| 5 | HIGH | Debug ligado em 0.0.0.0 | app.py:8, app.py:88 | Debugger do Werkzeug acessível na rede = execução remota de código |
| 6 | HIGH | Conexão SQLite global compartilhada entre threads | database.py:4-11 | `global db_connection` + `check_same_thread=False`; estado mutável global sem controle de transação |
| 7 | HIGH | Pedido sem transação e com corrida de estoque | models.py:133-169 | Valida estoque, depois insere pedido/itens e baixa estoque em `execute` separados; quantidade negativa aumenta o estoque |
| 8 | MEDIUM | N+1 e duplicação na listagem de pedidos | models.py:171-201, models.py:203-233 | 1 + N + N×M queries; as duas funções são cópias |
| 9 | MEDIUM | Notificações com `print` dentro do controller | controllers.py:208-210, controllers.py:247-250 | Efeito colateral acoplado ao fluxo HTTP |
| 10 | MEDIUM | Validação de tipo ausente | controllers.py:43-46, controllers.py:169-170 | `preco: "abc"` vira 500; login sem body vira 500 |
| 11 | LOW | Números mágicos no desconto | models.py:256-262 | Faixas 10000/5000/1000 e percentuais soltos no código |
| 12 | LOW | Imports não usados / `print` como log | database.py:2, models.py:2, controllers.py:8-11 | `os` e `sqlite3` sem uso; logs com `print` |

### Projeto 2 — ecommerce-api-legacy (Node.js/Express, LMS com checkout)

| # | Severidade | Problema | Local | Justificativa |
|---|---|---|---|---|
| 1 | CRITICAL | Credenciais e chave de gateway hardcoded | src/utils.js:1-7 | `dbPass` e `paymentGatewayKey: "pk_live_..."` no código |
| 2 | CRITICAL | Número do cartão e chave logados | src/AppManager.js:45 | `console.log` com cartão completo e chave (PCI) |
| 3 | CRITICAL | Hash de senha caseiro + senha padrão | src/utils.js:17-23, src/AppManager.js:68, src/AppManager.js:18 | `badCrypto` só repete 2 caracteres do base64; sem `pwd` a senha vira "123456"; seed em claro |
| 4 | CRITICAL | God Class | src/AppManager.js:4-139 | Uma classe abre o banco, cria schema, faz seed, registra rotas e tem toda a regra |
| 5 | HIGH | Escrita multi-etapa sem transação e órfãos | src/AppManager.js:50-62, src/AppManager.js:131-137 | Matrícula/pagamento/auditoria sem `BEGIN/COMMIT`; DELETE deixa matrículas e pagamentos (a própria resposta admite) |
| 6 | HIGH | Estado global mutável | src/utils.js:9-10 | `globalCache` cresce sem limite; `totalRevenue` exportado |
| 7 | MEDIUM | Callback hell + N+1 no relatório | src/AppManager.js:80-129 | Contadores manuais `coursesPending--`; 1 + cursos + 2×matrículas queries; ordem dos alunos não determinística |
| 8 | MEDIUM | Request malformado derruba o processo | src/AppManager.js:46 | `card` numérico → `cc.startsWith` lança dentro do callback do sqlite, sem captura |
| 9 | MEDIUM | Erros ignorados | src/AppManager.js:57, src/AppManager.js:92, src/AppManager.js:133-135 | `err` não checado; DELETE responde sucesso mesmo com erro |
| 10 | LOW | Nomes ruins | src/AppManager.js:29-33, src/utils.js:17 | `u, e, p, cid, cc`, `badCrypto` |
| 11 | LOW | Código morto e mágicos | src/AppManager.js:2, src/utils.js:19, src/AppManager.js:46 | `totalRevenue` importado e não usado; `10000`, prefixo `"4"` |

### Projeto 3 — task-manager-api (Python/Flask + SQLAlchemy, gerenciador de tarefas)

| # | Severidade | Problema | Local | Justificativa |
|---|---|---|---|---|
| 1 | CRITICAL | Senha com MD5 sem salt | models/user.py:27-32 | Reversível por rainbow table |
| 2 | CRITICAL | Hash da senha nas respostas | models/user.py:21 (usado em routes/user_routes.py:33, 85, 129, 209) | `to_dict()` devolve `password` em GET/POST/PUT `/users` e no `/login` |
| 3 | CRITICAL | Segredos hardcoded | app.py:13, services/notification_service.py:7-10 | `SECRET_KEY` e senha SMTP literais |
| 4 | HIGH | Debug em 0.0.0.0 | app.py:34 | Debugger exposto |
| 5 | HIGH | Regra de negócio e queries nas rotas | routes/report_routes.py:12-101, routes/task_routes.py:85-154 | `services/` existe mas não é usado; relatório com 13 queries dentro da rota |
| 6 | HIGH | DELETE de categoria deixa tasks órfãs | routes/report_routes.py:211-223 | `category_id` fica apontando para registro inexistente |
| 7 | MEDIUM | N+1 | routes/task_routes.py:41-57, routes/user_routes.py:22, routes/report_routes.py:55-56, routes/report_routes.py:163 | Query por task/usuário/categoria dentro de laço |
| 8 | MEDIUM | APIs deprecated | models/task.py:15-16, routes/task_routes.py:42, 67 (e outras) | `datetime.utcnow()` (Python 3.12) e `Query.get()` (SQLAlchemy 2.x) |
| 9 | MEDIUM | Regra de "atrasada" duplicada 6× | routes/task_routes.py:30-39, 71-80, 283-287; routes/user_routes.py:171-180; routes/report_routes.py:33-37, 132-135 | `Task.is_overdue()` (models/task.py:50-60) existe e ninguém usa |
| 10 | MEDIUM | `except:` sem tipo | routes/task_routes.py:62, 137, 204, 236 | Engole a causa e não loga |
| 11 | LOW | Imports e código morto | app.py:7, routes/task_routes.py:7, utils/helpers.py:57-116 | `os, sys, json, time` sem uso; `process_task_data` e constantes nunca usados |
| 12 | LOW | Números mágicos | routes/report_routes.py:24-28, routes/report_routes.py:45 | `p1..p5` por prioridade, `7` dias |

---

## B) Construção da skill

### Estrutura

```
.claude/skills/refactor-arch/
├── SKILL.md                              # prompt: 3 fases, formatos de saída, pausa obrigatória
└── references/
    ├── project-analysis.md               # heurísticas de linguagem, framework, banco, arquitetura, endpoints
    ├── anti-patterns-catalog.md          # 23 anti-patterns com sinais de detecção e severidade
    ├── audit-report-template.md          # formato do relatório
    ├── mvc-guidelines.md                 # camadas, direção de dependências, árvore-alvo por stack
    └── refactoring-playbook.md           # 15 transformações com antes/depois em Python e JS
```

### Decisões de design

- **SKILL.md curto e procedural, conhecimento nas referências.** O SKILL.md diz o que fazer em cada fase e qual referência ler naquele momento (progressive disclosure): a Fase 1 só carrega `project-analysis.md`, a Fase 2 carrega catálogo + template, a Fase 3 carrega guidelines + playbook.
- **Description como gatilho.** Diz o que a skill faz, quando usar (`/refactor-arch`, "refatorar para MVC", auditoria, code smells) e quando não usar (bug isolado, feature nova).
- **Saídas com formato fixo.** Os blocos `PHASE 1`, relatório e `PHASE 3` têm layout definido, para o resultado ser comparável entre projetos e fácil de checar.
- **Pausa explícita.** A Fase 2 termina com `Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]` e a instrução "PARE AQUI". O único arquivo que pode ser escrito antes da resposta é o relatório. Em execução não interativa a skill encerra após o relatório (a menos que receba `--yes`).
- **Linhas exatas.** A skill manda ler os arquivos com numeração e reler o trecho antes de escrever o número; cada finding traz uma evidência (trecho citado) para facilitar a conferência.
- **Contrato HTTP como critério de sucesso.** A Fase 3 começa com uma baseline (sobe a app original e chama todos os endpoints) e termina repetindo as mesmas chamadas. Diferenças só são aceitas se forem correções de segurança/integridade listadas no resumo.
- **Projetos já organizados.** As guidelines dizem para preservar o que está correto e mover só o que viola as camadas (caso do projeto 3, que manteve `models/`, `routes/` e `services/` na raiz e ganhou `config/`, `controllers/`, `middlewares/` e app factory).

### Catálogo de anti-patterns (23)

| Severidade | Itens | Por que entraram |
|---|---|---|
| CRITICAL (6) | AP01 segredos hardcoded, AP02 SQL injection, AP03 God Class, AP04 admin sem auth, AP05 senha sem hash/fraca, AP06 exposição de dados sensíveis | São os problemas que expõem dados ou impedem qualquer evolução; os três projetos têm vários deles |
| HIGH (5) | AP07 fat controller, AP08 estado global, AP09 sem DI, AP10 sem transação/órfãos, AP11 debug/CORS inseguro | Violações de MVC/SOLID que travam teste e manutenção |
| MEDIUM (7) | AP12 callback hell, AP13 N+1, AP14 duplicação, AP15 validação, AP16 erro espalhado, **AP17 APIs deprecated**, AP18 efeito colateral inline | Performance, consistência e manutenção |
| LOW (5) | AP19 mágicos, AP20 nomes, AP21 código morto, AP22 print/console.log, AP23 condicionais aninhadas | Legibilidade |

O AP17 traz uma tabela de APIs deprecated com o equivalente moderno (Python 3.12 `datetime.utcnow`, SQLAlchemy 2 `Query.get`, Flask 2.x/3.x, Node `new Buffer`/`url.parse`/`fs.exists`, Express 4→5) e comandos `grep` para encontrar cada uma.

### Agnosticismo de tecnologia

- Sinais de detecção descritos pelo conceito ("query montada com dado do request", "query dentro de laço") e só depois exemplificados por stack.
- `project-analysis.md` mapeia manifestos e frameworks de Python, Node, Java, Go, PHP, Ruby e C#, e traz padrões de rota de Flask, FastAPI, Django, Express, NestJS, Spring, Laravel, Gin e Rails.
- `mvc-guidelines.md` define as responsabilidades de cada camada de forma neutra e dá a árvore-alvo para Flask, Express e, resumidamente, Spring/Laravel/Go.
- O playbook mostra cada transformação em Python **e** JavaScript.
- A prova prática foi rodar a mesma skill, sem alteração, em Flask com SQL cru, Express com callbacks e Flask com SQLAlchemy.

### Desafios encontrados

- **Escrita do relatório fora do diretório do projeto.** Na primeira execução não interativa, a escrita em `../reports/` foi bloqueada pelas permissões. Adicionei o argumento `--report <caminho>` e a regra "se a escrita for negada, imprima o relatório e siga para a pergunta, sem tentar outro caminho".
- **Findings LOW resumidos.** Na primeira rodada do projeto 3 os LOW vieram agrupados num bloco só, sem arquivo:linha por item. Acrescentei ao SKILL.md que todo finding tem bloco completo, e na segunda rodada todos vieram no formato.
- **Bloco da Fase 1 no relatório.** No modo `-p` só a última mensagem aparece; passei a exigir que o arquivo salvo comece com o bloco da Fase 1.
- **Preservar contrato com correções de segurança.** Ex.: remover a senha da resposta muda o JSON. A regra ficou: diferença só por segurança/integridade e sempre listada.
- **Ordem não determinística no Node.** O relatório financeiro original monta a lista de alunos na ordem em que os callbacks terminam (rodando duas vezes saiu em ordens diferentes). Na refatoração a ordem passou a ser explícita (`ORDER BY c.id, e.id`).

### Como a skill foi executada

Usei o Claude Code. As fases 1 e 2 rodaram em cada projeto com a skill copiada para dentro dele:

```bash
cd code-smells-project && claude -p "/refactor-arch --report ../reports/audit-project-1.md"
cd ecommerce-api-legacy && claude -p "/refactor-arch --report ../reports/audit-project-2.md"
cd task-manager-api   && claude -p "/refactor-arch --report ../reports/audit-project-3.md"
```

Em modo não interativo a skill para na pergunta `Proceed with refactoring (Phase 3)? [y/n]`, como previsto (os três relatórios terminam nessa linha). A Fase 3 foi feita na sessão interativa, seguindo o SKILL.md: baseline dos endpoints, refatoração camada por camada pelo playbook, validação com o mesmo smoke test e nova varredura do catálogo.

---

## C) Resultados

### Findings por severidade (Fase 2)

| Projeto | CRITICAL | HIGH | MEDIUM | LOW | Total | Deprecated |
|---|---|---|---|---|---|---|
| 1 — code-smells-project | 6 | 6 | 5 | 5 | **22** | nenhuma (verificado) |
| 2 — ecommerce-api-legacy | 5 | 4 | 6 | 4 | **19** | nenhuma (verificado) |
| 3 — task-manager-api | 4 | 4 | 5 | 5 | **18** | `datetime.utcnow` e `Query.get` |

No projeto 1, os 12 itens da análise manual aparecem no relatório da skill (AP02, AP04, AP01/AP06, AP05, AP11, AP08, AP10, AP13/AP14, AP18, AP15, AP19, AP21/AP22).

### Antes / depois da estrutura

**Projeto 1**
```
ANTES                         DEPOIS
app.py  (rotas + SQL admin)   app.py                      # entry point
controllers.py                src/app.py                  # create_app (composition root)
models.py  (SQL + regra)      src/config/settings.py
database.py (global + seed)   src/database.py             # conexão por request, schema, seed
                              src/errors.py
                              src/models/      produto_model, usuario_model, pedido_model, domain
                              src/services/    produto, usuario, pedido, admin, notification
                              src/controllers/ produto, usuario, pedido, admin
                              src/views/routes.py
                              src/middlewares/ error_handler.py, auth.py
```

**Projeto 2**
```
ANTES                         DEPOIS
src/app.js                    src/server.js               # entry point
src/AppManager.js (tudo)      src/app.js                  # createApp (composition root)
src/utils.js (config+cache)   src/config/index.js
                              src/database/    connection.js (promises + transação), schema.js
                              src/models/      user, course, enrollment, payment, auditLog, domain
                              src/services/    checkout, report, user, paymentGateway, memoryCache
                              src/controllers/ checkout, report, user
                              src/routes/index.js
                              src/middlewares/ errorHandler, asyncHandler, requireAdmin
                              src/lib/passwordHasher.js, src/logger.js, src/errors.js
```

**Projeto 3**
```
ANTES                                   DEPOIS
app.py (config fixa + create_all)       app.py                 # create_app (entry + composition root)
models/ (MD5, utcnow, to_dict c/ senha) config/settings.py
routes/ (regra + queries)               errors.py
services/notification (não usado)       models/ (+ constants.py)
utils/helpers.py (quase todo morto)     services/   task, user, category, report, notification, base
                                        controllers/ task, user, category, report
                                        routes/     só blueprints -> controller (categories separado)
                                        middlewares/error_handler.py
                                        utils/helpers.py (utcnow, e-mail, cor, percentual)
```

### Checklist de validação

| Item | P1 code-smells | P2 ecommerce | P3 task-manager |
|---|---|---|---|
| **Fase 1** — linguagem | ✅ Python 3.12 | ✅ JavaScript / Node 22 | ✅ Python 3.12 |
| framework | ✅ Flask 3.1.1 | ✅ Express 4.22.1 (^4.18.2) | ✅ Flask 3.0.0 + Flask-SQLAlchemy 3.1.1 |
| domínio | ✅ e-commerce | ✅ LMS com checkout | ✅ gerenciador de tarefas |
| nº de arquivos | ✅ 4 (~780 linhas) | ✅ 3 (~180 linhas) | ✅ 15 (~1158 linhas) |
| **Fase 2** — segue o template | ✅ | ✅ | ✅ |
| arquivo + linhas exatos | ✅ (conferidos por amostragem) | ✅ | ✅ |
| ordenado CRITICAL → LOW | ✅ | ✅ | ✅ |
| ≥ 5 findings | ✅ 22 | ✅ 19 | ✅ 18 |
| APIs deprecated | ✅ verificado, nenhuma | ✅ verificado, nenhuma | ✅ 2 APIs, todas as ocorrências |
| pausa pedindo confirmação | ✅ | ✅ | ✅ |
| **Fase 3** — estrutura MVC | ✅ | ✅ | ✅ |
| config extraída (sem hardcoded) | ✅ `src/config/settings.py` | ✅ `src/config/index.js` | ✅ `config/settings.py` |
| models | ✅ | ✅ | ✅ |
| views/routes | ✅ `src/views/routes.py` | ✅ `src/routes/index.js` | ✅ `routes/` |
| controllers | ✅ | ✅ | ✅ |
| error handling centralizado | ✅ | ✅ | ✅ |
| entry point claro | ✅ `app.py` | ✅ `src/server.js` (`npm start`) | ✅ `app.py` |
| inicia sem erros | ✅ (com `-W error::DeprecationWarning`) | ✅ | ✅ (com `-W error::DeprecationWarning`) |
| endpoints originais respondem | ✅ 41/41 sem 5xx | ✅ 8/8 sem 5xx | ✅ 44/44 sem 5xx |

### Validação de endpoints (antes × depois)

`scripts/smoke_test.py` chama todos os endpoints originais com casos de sucesso e de erro, normaliza timestamps e compara as respostas (status + corpo). Arquivos completos em `reports/validation/`.

| Projeto | Chamadas | Idênticas | Diferentes (todas intencionais) |
|---|---|---|---|
| 1 | 41 | 35 | 6 |
| 2 | 8 | 5 | 3 |
| 3 | 44 | 39 | 5 |

Mudanças de comportamento intencionais:

| Projeto | Endpoint | Antes → depois | Motivo |
|---|---|---|---|
| 1 | `GET /health` | devolvia `secret_key`; `debug: true` → sem `secret_key`; `debug` reflete a config (padrão `false`) | AP01/AP06/AP11 |
| 1 | `GET /usuarios`, `GET /usuarios/<id>` | traziam `senha` → sem `senha` | AP06 |
| 1 | `POST /login` com `admin@loja.com' --` | 200 (logado como admin) → 401 | AP02 |
| 1 | `GET /produtos/busca?q=' OR '1'='1` | devolvia todos os produtos → lista vazia (termo tratado como texto) | AP02 |
| 1 | `POST /admin/query`, `POST /admin/reset-db` | abertos → exigem `X-Admin-Token` = `ADMIN_TOKEN` (403 sem token; com token, resposta igual) | AP04 |
| 1 | erros 500 | `{"erro": str(e)}` → `{"erro": "Erro interno do servidor"}` (detalhe só no log) | AP06/AP16 |
| 1 | entradas inválidas (`preco: "abc"`, item sem quantidade, quantidade ≤ 0, login sem body) | 500 ou estoque aumentando → 400 com mensagem | AP15 |
| 2 | `GET /api/admin/financial-report`, `DELETE /api/users/:id` | abertos → exigem `X-Admin-Token` | AP04 |
| 2 | `DELETE /api/users/:id` | `"Usuário deletado, mas as matrículas e pagamentos ficaram sujos no banco."` → `"Usuário deletado."`, apagando matrículas e pagamentos na mesma transação | AP10 |
| 2 | relatório após o DELETE | alunos "Unknown" e receita de pagamentos órfãos → sem órfãos | AP10 |
| 2 | relatório | ordem dos alunos dependia dos callbacks → ordem por matrícula | AP12 |
| 2 | checkout sem `pwd` | senha "123456" → senha aleatória; `card` numérico derrubava o processo → aceito | AP05/AP15 |
| 3 | `/users*`, `/login` | traziam `password` (hash MD5) → sem `password`; hash novo com scrypt e migração automática de MD5 no login | AP05/AP06 |
| 3 | `DELETE /categories/<id>` | tasks ficavam com `category_id` inválido → `category_id = null` | AP10 |
| 3 | entradas inválidas (`priority: "alta"`, `?priority=x`, PUT categoria sem body, cor inválida) | 500 → 400 | AP15 |

### Logs da aplicação rodando após a refatoração

Projeto 1 (`ADMIN_TOKEN=... PORT=5101 python app.py`):
```
 * Serving Flask app 'src.app'
 * Debug mode: off
 * Running on http://127.0.0.1:5101
INFO werkzeug: 127.0.0.1 - - "GET / HTTP/1.1" 200 -
INFO werkzeug: 127.0.0.1 - - "GET /health HTTP/1.1" 200 -
INFO werkzeug: 127.0.0.1 - - "GET /produtos HTTP/1.1" 200 -
WARNING src.services.admin_service: query administrativa executada
WARNING src.services.admin_service: banco de dados resetado via /admin/reset-db
$ python scripts/smoke_test.py run code-smells http://127.0.0.1:5101
-- 41/41 respostas sem erro 5xx
$ python scripts/smoke_test.py diff reports/reexecucao/code-smells-depois.json reports/validation/code-smells-depois.json
-- 35/41 respostas idênticas
$ curl -X POST localhost:5101/admin/reset-db        # sem token
403
```

Projeto 2 (`ADMIN_TOKEN=... PORT=5102 npm start`):
```
> node src/server.js
[INFO] LMS API rodando na porta 5102
[INFO] Processando cartão final 4444 no valor de 497
[INFO] Processando cartão final 4444 no valor de 997
[INFO] Processando cartão final 3333 no valor de 497
[INFO] usuário 1 removido
$ python scripts/smoke_test.py run ecommerce http://127.0.0.1:5102
-- 8/8 respostas sem erro 5xx
-- 5/8 respostas idênticas
$ curl localhost:5102/api/admin/financial-report    # sem token
Acesso negado 403
```

Projeto 3 (`python seed.py && PORT=5103 python app.py`):
```
Seed concluído com sucesso!
  3 usuários
  4 categorias
  10 tasks
 * Serving Flask app 'app'
 * Debug mode: off
 * Running on http://127.0.0.1:5103
INFO werkzeug: 127.0.0.1 - - "GET / HTTP/1.1" 200 -
INFO werkzeug: 127.0.0.1 - - "GET /tasks HTTP/1.1" 200 -
$ python scripts/smoke_test.py run task-manager http://127.0.0.1:5103
-- 44/44 respostas sem erro 5xx
-- 39/44 respostas idênticas
```

### Observações por stack

- **Flask + SQL cru (P1):** a maior parte do ganho veio de parametrizar as queries e tirar a conexão global (agora uma por request em `flask.g`). `with conn:` do sqlite3 deu transação com rollback de graça para o pedido. As listagens de pedidos caíram de 1 + N + N×M queries para 2.
- **Express + sqlite3 com callbacks (P2):** o passo mais importante foi promisificar o driver; com `async/await` a transação (`BEGIN/COMMIT/ROLLBACK`) ficou simples. Como é uma conexão só, as transações entram numa fila para não se misturarem. O relatório virou uma query com `LEFT JOIN`.
- **Flask + SQLAlchemy parcialmente organizado (P3):** a estrutura de pastas foi mantida; o trabalho foi esvaziar as rotas (regra → services, request/response → controllers), trocar APIs deprecated e corrigir N+1 com `joinedload` e `GROUP BY`. `-W error::DeprecationWarning` no boot garante que não sobrou `utcnow`.

### Revisão após a correção: CRITICAL/HIGH que tinham ficado abertos

Na primeira entrega, dois CRITICAL que a própria Fase 2 apontou continuaram no código da Fase 3:
- no projeto 3, qualquer cliente sem autenticação criava usuário `admin`, promovia contas e apagava contas;
- no projeto 1, o `/admin/query` ganhou token mas seguia executando qualquer SQL, inclusive escrita.

A causa estava na skill: o T6b só ensinava a colocar um token na rota, e a Fase 3 aceitava terminar com finding marcado como "pendente". Mudanças:

| Arquivo da skill | Mudança |
|---|---|
| `references/anti-patterns-catalog.md` (AP04) | sinais novos: papel vindo do body, alteração de papel/status/senha de outro usuário, `DELETE` de contas, token de login previsível, console SQL que aceita escrita **mesmo atrás de token** |
| `references/refactoring-playbook.md` (T6b) | três partes obrigatórias: (a) middleware de admin; (b) papel e contas só por admin, com identidade para alterar dados de outro usuário (token assinado no login); (c) console SQL só leitura (uma instrução `SELECT`, conexão read-only) ou removido. Mais a lista de ataques a repetir na validação |
| `SKILL.md` (Fase 3) | segurança vence compatibilidade; **gate de CRITICAL/HIGH** no passo 7 (varredura + Recommendation aplicada por completo + ataque repetido contra a app nova); passo 8: a fase não termina com CRITICAL/HIGH pendente ("fora do escopo", "compatibilidade" e TODO não valem) — se depender de decisão, para e pergunta; resumo final ganhou a seção `Security checks` |

Depois disso a skill rodou de novo nos três projetos (já refatorados), com o código atual como baseline. Relatórios e validação em `reports/reexecucao/`.

| Projeto | Findings na reexecução | CRITICAL/HIGH encontrados | Depois |
|---|---|---|---|
| 1 — code-smells-project | C3 · H2 · M2 · L3 | console SQL com escrita, relatório de vendas/dados de clientes/backoffice abertos, senhas fixas no seed, `/health` com `db_path`/`debug`, CORS aberto | 0 CRITICAL/HIGH |
| 2 — ecommerce-api-legacy | C1 · H0 · M2 · L2 | senha do cliente vazando no log quando `pwd` vinha numérico | 0 CRITICAL/HIGH |
| 3 — task-manager-api | C1 · H1 · M3 · L3 | criar/promover/apagar contas sem autorização, token `fake-jwt-token-<id>`, CORS aberto | 0 CRITICAL/HIGH |

Ataques repetidos contra as apps novas (todos falham agora):

| Projeto | Chamada | Antes → depois |
|---|---|---|
| 1 | `POST /admin/query` com `UPDATE`/`DELETE`/`WITH ... DELETE`/duas instruções, **com** token | 200 (dados alterados) → 400, dados intactos |
| 1 | `GET /relatorios/vendas`, `GET /usuarios`, `GET /pedidos`, escrita em `/produtos`, `PUT /pedidos/<id>/status` sem token | 200 → 403 |
| 1 | `POST /login` com `admin@loja.com` / `admin123` | 200 → 401 (senhas do seed vêm de `SEED_ADMIN_PASSWORD`/`SEED_USER_PASSWORD`) |
| 2 | `POST /api/checkout` com `pwd` numérico | 500 + senha no log → 400, log sem a senha |
| 3 | `POST /users` com `role: admin` sem token | 201 → 403 |
| 3 | `PUT /users/<id>` com `role`/`active`/e-mail/senha sem credencial, ou com `fake-jwt-token-<id>` | 200 → 401 |
| 3 | `PUT /users/<id>` com o token de **outro** usuário | — → 403 |
| 3 | `DELETE /users/<id>` sem token | 200 (apagou) → 403 |

Validação com o smoke test (cenários ampliados com os ataques):

| Projeto | Chamadas | Idênticas à baseline da reexecução | Diferenças (todas intencionais) | 5xx |
|---|---|---|---|---|
| 1 | 65 | 40 | 25 | 0 (antes 5) |
| 2 | 19 | 12 | 7 | 0 |
| 3 | 60 | 42 | 18 | 0 (antes 3) |

Cada diferença está em `reports/reexecucao/*-diff.txt` e corresponde a um item de "Intentional behavior changes" do resumo da Fase 3; o README de cada projeto descreve o comportamento novo (autorização, variáveis).

### Segunda revisão: recomendação aplicada pela metade

O finding 11 (HIGH, AP10) do `reports/audit-project-1.md` pedia três coisas: transação na criação do pedido, baixa condicional de estoque e **política explícita para os itens ao deletar produto**. As duas primeiras foram feitas; a terceira não, e o `DELETE` do produto continuava deixando `itens_pedido` órfão.

| Arquivo da skill | Mudança |
|---|---|
| `references/refactoring-playbook.md` (T10) | novo **T10b — Exclusão de registro pai com filhos**: escolher bloquear, cascata ou desvincular para cada relação, com antes/depois em Python e JS e verificação de órfãos |
| `SKILL.md` (Fase 3) | cada Recommendation é quebrada em itens antes de codar; o finding só fecha com todos aplicados, e o resumo final lista `item — arquivo:linha`. Inconsistência de dados também é reproduzida e conferida no banco |
| `references/anti-patterns-catalog.md` (AP10) | passa a apontar para T10a e T10b |
| `references/refactoring-playbook.md` (T6b) | dono do registro vem do token, nunca do body; console SQL não lê coluna sensível |

Depois a skill rodou de novo no `code-smells-project`: relatório em `reports/reexecucao-2/audit-project-1.md` (C0 · H3 · M5 · L2). Os 10 findings foram corrigidos. Itens e onde foram aplicados:

| Finding | Item da recomendação | Onde |
|---|---|---|
| 3 — AP10 | bloquear exclusão com checagem e `DELETE` na mesma instrução | `src/models/produto_model.py` (`deletar`) |
| 3 — AP10 | responder 409 por `ConflictError` | `src/services/produto_service.py` (`deletar`), `src/errors.py` |
| 3 — AP10 | manter 200 sem pedidos, 404 inexistente e a baixa condicional | `src/services/produto_service.py`, `src/models/pedido_model.py` (`criar`) |
| 1 — AP04 | login devolve token assinado e com validade | `src/services/token_service.py`, `src/controllers/usuario_controller.py` |
| 1 — AP04 | `POST /pedidos` exige o token e recusa `usuario_id` divergente | `src/middlewares/auth.py` (`login_required`), `src/services/pedido_service.py` (`criar`) |
| 2 — AP06 | negar leitura de `usuarios.senha` e limitar o tempo | `src/console_sql.py` (`connect_readonly`) |
| 2 — AP06 | limitar as linhas devolvidas | `src/services/admin_service.py` (`executar_query`) |
| 4 — AP09 | SQL administrativo num `AdminModel` injetado; service e controller sem `sqlite3` | `src/models/admin_model.py`, `src/app.py` |
| 5 — AP10 | cancelamento devolve o estoque na mesma transação, uma vez só; cancelado é estado final | `src/models/pedido_model.py` (`atualizar_status`) |
| 6 — AP10 | seed checa cada tabela; índice único em `lower(email)`; e-mail repetido em banco antigo é renomeado, sem apagar conta | `src/seed.py` (`popular`), `src/migracao.py` (`garantir_email_unico`), `src/models/usuario_model.py` (`criar`) |
| 7 — AP15 | leitor único de corpo JSON; preço finito, estoque inteiro, descrição texto, ids até 64 bits | `src/controllers/corpo_json.py`, `src/services/produto_service.py`, `src/services/pedido_service.py`, `src/views/routes.py` |
| 8 — AP16 | 404/405 em JSON; query vazia e 403 pelas exceções de domínio | `src/middlewares/error_handler.py`, `src/middlewares/auth.py`, `src/services/admin_service.py` |
| 9 — AP19 | constantes de status na notificação | `src/services/notification_service.py` |
| 10 — AP20 | `id` → `produto_id` / `usuario_id` | `src/controllers/`, `src/views/routes.py` |

| Chamada | Antes → depois |
|---|---|
| `DELETE /produtos/1` com pedido existente | 200 e 1 item órfão → 409 e 0 órfãos |
| `DELETE /produtos/11` sem pedidos | 200 → 200 |
| `POST /pedidos` sem token ou com token inválido | 201 → 401 |
| `POST /pedidos` com `usuario_id` de outro usuário | 201 → 403 |
| `POST /admin/query` lendo `usuarios.senha` (direto, `SELECT *` ou via `WITH`) | 200 com os hashes → 400 |
| `PUT /pedidos/<id>/status` com `cancelado` | estoque não voltava → volta; repetir, sair de `cancelado` ou cancelar pedido já enviado ou entregue → 409 |
| corpo JSON `[1]` em qualquer rota que lê JSON | 500 → 400 |
| 8 cadastros simultâneos com o mesmo e-mail | — → um 201 e sete 400 |
| 8 cancelamentos simultâneos do mesmo pedido | — → um 200 e sete 409, estoque devolvido uma vez |

Com isso aplicado, a skill rodou mais uma vez (`reports/reexecucao-2/audit-project-1-final.md`: C0 · H0 · M4 · L5) e esses 9 findings também foram corrigidos:

| Finding | Como foi resolvido | Onde |
|---|---|---|
| 1 — AP10 | chaves estrangeiras com `ON DELETE RESTRICT`, `NOT NULL` e `CHECK`; banco antigo é migrado no boot | `src/schema.py`, `src/migracao.py` |
| 2 — AP15 | corpo até 1 MB (413), pedido até 100 itens, limite na busca e na descrição | `src/config/settings.py`, `src/models/domain.py`, services |
| 3 — AP15 | preço e estoque com teto, nome em branco recusado, senha com 8 caracteres ou mais em cadastro novo | `src/services/produto_service.py`, `src/services/usuario_service.py` |
| 4 — AP15 | filtro zero respeitado, login sem diferenciar maiúsculas no e-mail, `%` e `_` como texto na busca, uma regra só para inteiros | `src/models/`, `src/services/conversao.py` |
| 5 a 8 — LOW | conexão do console injetada, conversor de inteiro único, erro do health traduzido no service, constantes | `src/app.py`, `src/services/`, `src/errors.py`, `src/models/domain.py` |
| 9 — LOW | coluna `ativo` documentada como reservada (tirá-la mudaria o contrato) | `src/schema.py` |

A última auditoria (`reports/reexecucao-2/audit-project-1-final-2.md`: C0 · H0 · M3 · L6) foi tratada da mesma forma:

| Finding | Como foi resolvido | Onde |
|---|---|---|
| 1 — AP06 | login compara com hash fictício quando a conta não existe; cadastro e login com limite por minuto e por IP (429) | `src/services/usuario_service.py`, `src/middlewares/limite.py` |
| 2 — AP10 | `PUT /produtos/<id>` aceita `estoque_lido` e responde 409 se o estoque mudou; 404 se o produto sumiu | `src/services/produto_service.py`, `src/models/produto_model.py` |
| 3 — AP15 | transições de status definidas em `ORIGENS_STATUS` e conferidas no `UPDATE`; `entregue` e `cancelado` são finais | `src/models/domain.py`, `src/models/pedido_model.py` |
| 4 — LOW | `database.py` separado em schema, seed e console SQL | `src/schema.py`, `src/seed.py`, `src/console_sql.py` |
| 5 — LOW | `/health` só mostra contagens e ambiente para o admin | `src/services/admin_service.py` |
| 6 a 9 — LOW | aviso sem `SECRET_KEY`, senha mínima no seed, constantes na migração, ramo morto removido | `src/config/settings.py`, `src/seed.py`, `src/migracao.py`, `src/models/pedido_model.py` |

Smoke test: 127 chamadas, 63 idênticas, 64 diferenças intencionais (inclui o campo novo `token` no `/login`) e nenhum 5xx (antes 14). Detalhe em `reports/reexecucao-2/code-smells-diff.txt`.

### Pendências e limites conhecidos (só MEDIUM/LOW ou decisão de produto)

- **Projeto 1, dados de clientes:** `/usuarios` e `/pedidos/usuario/<id>` continuam só para admin; o token do login hoje serve para criar pedido.
- **Projeto 3:** `GET /users` ainda lista o e-mail de todos os usuários (contrato original); escrita em tasks e categorias segue aberta (não é gestão de contas); tokens não são revogados ao trocar a senha.
- **Projeto 2:** comprar com o e-mail de um cliente existente matricula aquela conta (comportamento original; não altera papel, senha nem dados).
- Não há testes automatizados nos projetos; a validação é o smoke test de ponta a ponta.

---

## D) Como executar

### Pré-requisitos
- Python 3.12+ e Node.js 18+ (testado com Python 3.12.10 e Node 22.12)
- Claude Code (para invocar a skill)

### Invocar a skill
```bash
cd code-smells-project      # ou ecommerce-api-legacy / task-manager-api
claude "/refactor-arch"     # interativo: para na Fase 2 e pergunta antes de alterar arquivos
# relatório em outro caminho:
claude "/refactor-arch --report ../reports/audit-project-1.md"
```

### Rodar cada projeto
```bash
# Projeto 1
cd code-smells-project
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
PORT=5101 ADMIN_TOKEN=troque SEED_ADMIN_PASSWORD=admin123 SEED_USER_PASSWORD=senha123 python app.py

# Projeto 2
cd ecommerce-api-legacy
npm install
PORT=5102 ADMIN_TOKEN=troque npm start

# Projeto 3
cd task-manager-api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python seed.py
PORT=5103 ADMIN_TOKEN=troque SECRET_KEY=troque python app.py
```
Variáveis de cada projeto: ver `.env.example` dentro dele.

### Validar
Com a API no ar (banco recém-criado: apague `loja.db` / rode `seed.py` antes):
```bash
ADMIN_TOKEN=troque python scripts/smoke_test.py run code-smells  http://127.0.0.1:5101 --out /tmp/p1.json
ADMIN_TOKEN=troque python scripts/smoke_test.py run ecommerce    http://127.0.0.1:5102 --out /tmp/p2.json
ADMIN_TOKEN=troque python scripts/smoke_test.py run task-manager http://127.0.0.1:5103 --out /tmp/p3.json

# comparar com as respostas registradas na última reexecução de cada projeto
python scripts/smoke_test.py diff reports/reexecucao-2/code-smells-depois.json /tmp/p1.json
python scripts/smoke_test.py diff reports/reexecucao/ecommerce-depois.json   /tmp/p2.json
python scripts/smoke_test.py diff reports/reexecucao/task-manager-depois.json /tmp/p3.json
```
O registro do projeto 1 usa as senhas de exemplo do comando acima (o smoke test faz login com elas). Os tokens assinados do login (projeto 3) mudam a cada execução; fora isso as respostas devem ser idênticas. A comparação com a versão original continua em `reports/validation/`.
