```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python (versão não declarada; .venv com 3.12.10)
Framework:     Flask 3.1.1
Dependencies:  flask-cors 5.0.1 (itsdangerous e Werkzeug vêm com o Flask)
Domain:        e-commerce (produtos, usuários, pedidos e itens de pedido)
Architecture:  Em camadas (MVC): src/app.py é o composition root e injeta models, services e controllers
Entry point:   app.py (python app.py, porta 5000, configurável por PORT)
Source files:  26 files analyzed | ~1400 lines of code
DB tables:     produtos, usuarios, pedidos, itens_pedido (SQLite, SQL cru)
Endpoints:     19 (ver inventário)
================================
```

================================
ARCHITECTURE AUDIT REPORT
================================
Project: code-smells-project
Stack:   Python + Flask 3.1.1
Files:   26 analyzed | ~1400 lines of code
Date:    2026-12-23

## Summary
CRITICAL: 0 | HIGH: 0 | MEDIUM: 3 | LOW: 6

| # | Severity | ID | Finding | Location |
|---|---|---|---|---|
| 1 | MEDIUM | AP06 | Login e cadastro revelam se um e-mail tem conta | src/services/usuario_service.py:46-47, src/services/usuario_service.py:58-63 |
| 2 | MEDIUM | AP10 | Edição de produto sobrescreve o estoque | src/services/produto_service.py:41-45, src/models/produto_model.py:55-61 |
| 3 | MEDIUM | AP15 | Troca de status sem validar a transição | src/services/pedido_service.py:78-82, src/models/pedido_model.py:93-96 |
| 4 | LOW | AP03 | `database.py` com várias responsabilidades | src/database.py:23-79, src/database.py:82-105, src/database.py:123-160, src/database.py:163-178 |
| 5 | LOW | AP06 | `/health` público mostra contagens e ambiente | src/services/admin_service.py:25-31, src/views/routes.py:24 |
| 6 | LOW | AP11 | `SECRET_KEY` aleatória sem aviso | src/config/settings.py:20 |
| 7 | LOW | AP15 | Senha do seed sem tamanho mínimo | src/database.py:108-111 |
| 8 | LOW | AP19 | Literais de domínio repetidos na migração | src/migracao.py:14, src/migracao.py:17, src/migracao.py:21, src/migracao.py:23, src/migracao.py:27 |
| 9 | LOW | AP21 | Ramo "Desconhecido" inalcançável | src/models/pedido_model.py:66, src/models/pedido_model.py:69, src/models/pedido_model.py:79 |

## Findings

### 1. [MEDIUM] AP06 — Login e cadastro revelam se um e-mail tem conta
File: src/services/usuario_service.py:46-47, src/services/usuario_service.py:58-63
Evidence: `if usuario and usuario["senha"] and check_password_hash(usuario["senha"], senha):`
Description: O hash só é calculado quando a conta existe e tem senha. Em teste local (mediana de 15 chamadas), o login com senha errada levou 136 ms para e-mail cadastrado e 0,8 ms para e-mail inexistente. O cadastro também confirma a existência com "Email já cadastrado". Severidade reduzida de HIGH para MEDIUM porque só a existência da conta vaza, nenhum outro dado.
Impact: Qualquer pessoa consegue descobrir quais e-mails são clientes da loja e concentrar tentativas de senha neles.
Recommendation: Comparar com um hash fictício quando a conta não existir ou não tiver senha, para igualar o tempo. No cadastro, limitar tentativas por origem, já que esconder a mensagem exigiria confirmação por e-mail (playbook T14).

### 2. [MEDIUM] AP10 — Edição de produto sobrescreve o estoque
File: src/services/produto_service.py:41-45, src/models/produto_model.py:55-61
Evidence: `"UPDATE produtos SET nome = ?, descricao = ?, preco = ?, estoque = ?, categoria = ? WHERE id = ?"`
Description: O `PUT /produtos/<id>` exige `estoque` e grava o valor absoluto, sem conferir se mudou desde a leitura. O resultado do UPDATE também é ignorado: se o produto for apagado depois da checagem, a resposta ainda é sucesso. Severidade reduzida de HIGH para MEDIUM porque é uma escrita única, só de admin, e depende de concorrência com um pedido.
Impact: O admin lê estoque 10, um pedido baixa para 8 e a edição da descrição regrava 10; a loja passa a vender unidades que não tem.
Recommendation: Aceitar o estoque lido pelo cliente (ou uma versão) e incluir a condição no `WHERE`, respondendo 409 se mudou; devolver 404 quando `rowcount` for 0 (playbook T10).

### 3. [MEDIUM] AP15 — Troca de status sem validar a transição
File: src/services/pedido_service.py:78-82, src/models/pedido_model.py:93-96
Evidence: `if status not in domain.STATUS_PEDIDO:`
Description: O service só confere se o status existe, e o model só bloqueia a saída de `cancelado`. Em teste, um pedido foi de `entregue` para `pendente`, voltou a `entregue` e foi a `cancelado`, tudo com 200.
Impact: Pedido entregue pode voltar ao início do fluxo, e cancelá-lo devolve ao estoque unidades que já estão com o cliente.
Recommendation: Definir em `domain.py` as transições permitidas por status e responder 409 nas demais, com a condição no `UPDATE` (playbook T15).

### 4. [LOW] AP03 — `database.py` com várias responsabilidades
File: src/database.py:23-79, src/database.py:82-105, src/database.py:123-160, src/database.py:163-178
Evidence: `SCHEMA = (`, `PRODUTOS_SEED = [`, `def connect_readonly(path, tempo_max):`, `def init_db(path, admin_password="", user_password=""):`
Description: Um módulo de 178 linhas reúne schema, dados de exemplo, conexão por requisição, proteção do console SQL e correção de e-mails repetidos. Severidade reduzida de CRITICAL para LOW porque tudo é infraestrutura de banco, em funções curtas, sem rota nem regra de negócio.
Impact: Mudar o seed ou o console obriga a mexer no mesmo arquivo da conexão usada por toda a API.
Recommendation: Separar schema, seed e conexão do console em módulos próprios, deixando em `database.py` a conexão por requisição e o `init_app` (playbook T3).

### 5. [LOW] AP06 — `/health` público mostra contagens e ambiente
File: src/services/admin_service.py:25-31, src/views/routes.py:24
Evidence: `"counts": contagens,` e `"ambiente": self.settings.APP_ENV,`
Description: A rota aberta devolve o total de produtos, usuários e pedidos, a versão e o ambiente. Severidade reduzida de HIGH para LOW porque são só totais, sem segredo nem dado pessoal.
Impact: Um concorrente pode consultar a rota todo dia e estimar o volume de vendas e de cadastros.
Recommendation: Deixar em `/health` só o estado da API e do banco e mover contagens e ambiente para uma rota de admin; isso muda o corpo atual da resposta (playbook T14).

### 6. [LOW] AP11 — `SECRET_KEY` aleatória sem aviso
File: src/config/settings.py:20
Evidence: `self.SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)`
Description: Sem a variável, cada processo gera a própria chave e nada é registrado no log. O comportamento está documentado no README. Severidade reduzida de HIGH para LOW porque a falha é para o lado seguro: tokens são recusados, não aceitos.
Impact: Com mais de um processo, o token emitido por um é recusado pelo outro, e o cliente recebe 401 intermitente sem pista no log.
Recommendation: Registrar um warning no boot quando a chave for gerada, ou exigir `SECRET_KEY` quando `APP_ENV` for `producao` (playbook T1).

### 7. [LOW] AP15 — Senha do seed sem tamanho mínimo
File: src/database.py:108-111
Evidence: `return generate_password_hash(senha) if senha else None`
Description: O cadastro exige `SENHA_MIN` (8) caracteres, mas as senhas de `SEED_ADMIN_PASSWORD` e `SEED_USER_PASSWORD` são aceitas com qualquer tamanho. Severidade reduzida de MEDIUM para LOW porque o valor vem de quem opera a API, não de um cliente.
Impact: As contas de exemplo, de e-mail conhecido, podem subir com senha trivial.
Recommendation: Aplicar `domain.SENHA_MIN` também no seed e falhar o boot com mensagem clara (playbook T15).

### 8. [LOW] AP19 — Literais de domínio repetidos na migração
File: src/migracao.py:14, src/migracao.py:17, src/migracao.py:21, src/migracao.py:23, src/migracao.py:27
Evidence: `COALESCE(tipo, 'cliente')`, `COALESCE(categoria, 'geral')`, `COALESCE(status, 'pendente')`
Description: Os valores padrão estão escritos à mão no SQL, embora existam em `domain.py` (`TIPO_USUARIO_PADRAO`, `CATEGORIA_PADRAO`, `STATUS_INICIAL`) e o schema já use as constantes.
Impact: Se um padrão mudar em `domain.py`, a migração continua gravando o valor antigo.
Recommendation: Usar as constantes de `domain.py`, ou comentar que os valores estão congelados de propósito por serem de uma migração (playbook T13).

### 9. [LOW] AP21 — Ramo "Desconhecido" inalcançável
File: src/models/pedido_model.py:66, src/models/pedido_model.py:69, src/models/pedido_model.py:79
Evidence: `item["produto_nome"] if item["produto_existe"] is not None else "Desconhecido"`
Description: `itens_pedido.produto_id` é `NOT NULL` com chave estrangeira `ON DELETE RESTRICT`, e a migração cria um "Produto removido" para itens antigos. O `LEFT JOIN` sempre encontra o produto, então o texto alternativo não é usado.
Impact: Quem lê o código supõe que ainda podem existir itens órfãos.
Recommendation: Trocar por `JOIN` e remover `produto_existe` e o texto alternativo (limpeza de código morto, conforme o AP21 do catálogo).

## Deprecated APIs
Nenhuma encontrada para Python 3.12.10, Flask 3.1.1 e flask-cors 5.0.1. A busca pelos padrões do catálogo não teve resultado, e a API rodou os testes desta auditoria com `-W error::DeprecationWarning` sem falhar.

## Endpoint inventory (contrato a preservar)
| Method | Route | Handler |
|---|---|---|
| GET | / | src/controllers/admin_controller.py:10 |
| GET | /health | src/controllers/admin_controller.py:24 |
| GET | /produtos | src/controllers/produto_controller.py:25 |
| GET | /produtos/busca | src/controllers/produto_controller.py:31 |
| GET | /produtos/<id> | src/controllers/produto_controller.py:28 |
| POST | /produtos (admin) | src/controllers/produto_controller.py:41 |
| PUT | /produtos/<id> (admin) | src/controllers/produto_controller.py:45 |
| DELETE | /produtos/<id> (admin) | src/controllers/produto_controller.py:49 |
| GET | /usuarios (admin) | src/controllers/usuario_controller.py:12 |
| GET | /usuarios/<id> (admin) | src/controllers/usuario_controller.py:15 |
| POST | /usuarios | src/controllers/usuario_controller.py:18 |
| POST | /login | src/controllers/usuario_controller.py:25 |
| POST | /pedidos (login) | src/controllers/pedido_controller.py:11 |
| GET | /pedidos (admin) | src/controllers/pedido_controller.py:18 |
| GET | /pedidos/usuario/<id> (admin) | src/controllers/pedido_controller.py:21 |
| PUT | /pedidos/<id>/status (admin) | src/controllers/pedido_controller.py:24 |
| GET | /relatorios/vendas (admin) | src/controllers/pedido_controller.py:29 |
| POST | /admin/reset-db (admin) | src/controllers/admin_controller.py:27 |
| POST | /admin/query (admin) | src/controllers/admin_controller.py:31 |

Total: 9 findings
================================
Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
