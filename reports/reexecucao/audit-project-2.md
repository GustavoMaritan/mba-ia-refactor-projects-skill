```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      JavaScript (Node.js — engines não declarado; runtime local v22.12.0)
Framework:     Express ^4.18.2 (resolvido 4.22.1 no package-lock.json)
Dependencies:  express 4.22.1, sqlite3 5.1.7 (hash com crypto.scrypt nativo)
Domain:        LMS com checkout (users, courses, enrollments, payments, audit_logs)
Architecture:  Em camadas (MVC) — src/app.js:21-50 monta models → services → controllers por injeção; config, database, routes e middlewares isolados
Entry point:   src/server.js (npm start → node src/server.js, porta 3000 via PORT em src/config/index.js:3)
Source files:  26 files analyzed | ~522 lines of code
DB tables:     users, courses, enrollments, payments, audit_logs (SQLite :memory: por padrão via DATABASE_FILE, schema + seed no boot)
Endpoints:     3 (POST /api/checkout, GET /api/admin/financial-report, DELETE /api/users/:id)
================================
```

================================
ARCHITECTURE AUDIT REPORT
================================
Project: ecommerce-api-legacy
Stack:   JavaScript (Node.js) + Express 4.22.1
Files:   26 analyzed | ~522 lines of code
Date:    2026-12-16

## Summary
CRITICAL: 1 | HIGH: 0 | MEDIUM: 2 | LOW: 2

| # | Severity | ID | Finding | Location |
|---|---|---|---|---|
| 1 | CRITICAL | AP06 | Senha em claro no log de erro (pwd não-string) | src/controllers/checkoutController.js:5-8, src/lib/passwordHasher.js:8, src/middlewares/errorHandler.js:8 |
| 2 | MEDIUM | AP15 | Validação de entrada incompleta no checkout e no DELETE | src/controllers/checkoutController.js:5-8, src/controllers/userController.js:4 |
| 3 | MEDIUM | AP16 | Erros de cliente viram 500 e exclusão inexistente responde sucesso | src/middlewares/errorHandler.js:6-9, src/services/userService.js:7-13, src/controllers/userController.js:4-5 |
| 4 | LOW | AP21 | Código morto (verifyPassword, cache só de escrita) | src/lib/passwordHasher.js:12-17, src/services/memoryCache.js:1-21, src/services/checkoutService.js:31, src/app.js:11, src/app.js:34 |
| 5 | LOW | AP22 | `console.error` fora do logger no boot | src/server.js:19 |

Verificação explícita dos sinais de AP04 (T6b): não há criação/alteração de papel (`role`/`is_admin`) nem console SQL no projeto; `GET /api/admin/financial-report` e `DELETE /api/users/:id` já passam por `requireAdmin` (src/routes/index.js:8-9), que nega quando `ADMIN_TOKEN` não está definido e compara em tempo constante (src/middlewares/requireAdmin.js:3-15). Chamadas sem token e com token errado responderam 403 contra a app atual. Nenhum segredo literal (grep do AP01 sem resultado), nenhum SQL montado com template literal (grep do AP02 sem resultado), escritas multi-etapas em transação (src/services/checkoutService.js:17-29, src/services/userService.js:8-12).

## Findings

### 1. [CRITICAL] AP06 — Senha em claro no log de erro (pwd não-string)
File: src/controllers/checkoutController.js:5-8, src/lib/passwordHasher.js:8, src/middlewares/errorHandler.js:8
Evidence: `return { name: usr, email: eml, password: pwd, ... }` sem checar o tipo de `pwd`; `crypto.scryptSync(password, salt, KEY_LENGTH)`; `logger.error(err);` — log real: `[ERROR] TypeError [ERR_INVALID_ARG_TYPE]: The "password" argument must be of type string ... Received type number (123)`
Description: Quando o cliente envia `pwd` numérico, o `scryptSync` lança `TypeError` cuja mensagem contém o valor recebido, e o error handler grava a exceção inteira no log. A senha do usuário aparece em claro no log do servidor.
Impact: Senhas de clientes vão para stdout/agregadores de log, acessíveis a quem lê logs. Severidade do catálogo para senha (CRITICAL) mantida.
Recommendation: Validar na borda que `pwd`, quando enviado, é string (400 `Bad Request` caso contrário), para que o valor nunca chegue ao hash como outro tipo; o hasher recusa não-string sem ecoar o valor (playbook T15 + T14).

### 2. [MEDIUM] AP15 — Validação de entrada incompleta no checkout e no DELETE
File: src/controllers/checkoutController.js:5-8, src/controllers/userController.js:4
Evidence: `if (!usr || !eml || !courseId || !card) throw new AppError('Bad Request', 400);` e `await userService.delete(req.params.id);`
Description: O checkout só testa presença: `eml` como objeto (`{"x":1}`) ou sem formato de e-mail (`"nao-email"`) é aceito e gravado; `usr` aceita qualquer tipo; `c_id` não é checado como inteiro; `card` aceita qualquer string ("4111"). O `:id` do DELETE não é validado (`/api/users/abc` responde 200).
Impact: Dados inválidos persistidos (usuário com e-mail `[object Object]`), tipos errados viram 500 (ver finding 1) em vez de 400.
Recommendation: Validador na borda com tipos e formatos (strings não vazias, e-mail com formato, `c_id` inteiro positivo, cartão só com dígitos, `pwd` string opcional, `:id` inteiro positivo), mantendo a resposta `400 Bad Request` (playbook T15).

### 3. [MEDIUM] AP16 — Erros de cliente viram 500 e exclusão inexistente responde sucesso
File: src/middlewares/errorHandler.js:6-9, src/services/userService.js:7-13, src/controllers/userController.js:4-5
Evidence: `if (err.type === 'entity.parse.failed') return res.status(400).send('Bad Request'); logger.error(err); res.status(500).send('Erro interno');` e `await this.users.delete(userId);` sem olhar `changes`
Description: Só o JSON malformado é tratado como erro de cliente; corpo acima do limite (`PayloadTooLargeError`, 413) e charset não suportado (415) viram `500 Erro interno` com stack no log como ERROR. O DELETE responde `Usuário deletado.` para ids inexistentes e loga "usuário 999 removido".
Impact: Status enganosos para o cliente (sucesso que não aconteceu, 500 para erro do próprio cliente) e ruído de erro no log.
Recommendation: No error handler, respeitar `err.status` 4xx com `err.expose` dos erros do body-parser; no service, levantar `NotFoundError('Usuário não encontrado')` quando nenhuma linha for removida (playbook T6).

### 4. [LOW] AP21 — Código morto (verifyPassword, cache só de escrita)
File: src/lib/passwordHasher.js:12-17, src/services/memoryCache.js:1-21, src/services/checkoutService.js:31, src/app.js:11, src/app.js:34
Evidence: `function verifyPassword(password, stored) {` exportada e nunca importada; `this.cache.set(\`last_checkout_${result.userId}\`, course.title);` sem nenhum `cache.get`
Description: Não há login no projeto, então `verifyPassword` não tem chamador; o `MemoryCache` é só escrito no checkout e nunca lido (herança do antigo `globalCache`).
Impact: Código e estado em memória sem função, que confundem quem mantém.
Recommendation: Remover `verifyPassword`, o `MemoryCache` e sua injeção (catálogo AP21).

### 5. [LOW] AP22 — `console.error` fora do logger no boot
File: src/server.js:19
Evidence: `console.error('falha ao iniciar', err);`
Description: A falha de boot é escrita direto no console, fora do logger configurado no composition root.
Impact: Formato de log inconsistente com o restante da aplicação.
Recommendation: Criar o logger antes do `main()` e usar `logger.error` (catálogo AP22).

## Deprecated APIs
Nenhuma encontrada para Node.js 22 + Express 4.22.1 (grep por `new Buffer(`, `url.parse(`, `fs.exists(`, `createCipher(`, `req.param(`, `bodyParser`, `res.sendfile`, `app.del(` sem resultado; código usa `const/let` e `async/await`).

## Endpoint inventory (contrato a preservar)
| Method | Route | Handler |
|---|---|---|
| POST | /api/checkout | src/routes/index.js:7 → src/controllers/checkoutController.js:13 |
| GET | /api/admin/financial-report | src/routes/index.js:8 → src/controllers/reportController.js:3 (requireAdmin) |
| DELETE | /api/users/:id | src/routes/index.js:9 → src/controllers/userController.js:3 (requireAdmin) |

Total: 5 findings
================================
Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
