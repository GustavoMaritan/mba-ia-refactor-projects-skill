```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python (versão não declarada; .venv local com 3.12.10)
Framework:     Flask 3.1.1
Dependencies:  flask-cors 5.0.1; werkzeug 3.1.9 e itsdangerous 2.2.0 (transitivas, usadas direto); sqlite3 (stdlib)
Domain:        e-commerce (produtos, usuários, pedidos, itens de pedido, relatório de vendas)
Architecture:  Em camadas (MVC) — src/app.py é o composition root; config, models, services, controllers, views e middlewares separados
Entry point:   app.py (python app.py, porta 5000, configurável via PORT)
Source files:  31 files analyzed (7 são __init__.py vazios) | ~1244 lines of code
DB tables:     produtos, usuarios, pedidos, itens_pedido (SQLite, SQL cru)
Endpoints:     19 (ver inventário)
================================
```

================================
ARCHITECTURE AUDIT REPORT
================================
Project: code-smells-project
Stack:   Python + Flask 3.1.1
Files:   31 analyzed | ~1244 lines of code
Date:    2026-12-23

## Summary
CRITICAL: 0 | HIGH: 0 | MEDIUM: 4 | LOW: 5

| # | Severity | ID | Finding | Location |
|---|---|---|---|---|
| 1 | MEDIUM | AP10 | Schema sem chaves estrangeiras nem restrições | src/database.py:18-49, src/database.py:73-76 |
| 2 | MEDIUM | AP15 | Entrada sem limite de tamanho causa 500 | src/services/pedido_service.py:31-43, src/models/produto_model.py:18-19, src/models/produto_model.py:24-26, src/services/produto_service.py:77-78, src/app.py:33-38 |
| 3 | MEDIUM | AP15 | Valores sem sentido aceitos (preço sem teto, texto em branco, senha de 1 caractere) | src/services/produto_service.py:83-90, src/services/usuario_service.py:33-41, src/services/pedido_service.py:61 |
| 4 | MEDIUM | AP15 | Regras de entrada inconsistentes (filtro zero, e-mail, curingas, quantidade) | src/models/produto_model.py:24-35, src/models/usuario_model.py:26-29, src/services/usuario_service.py:37, src/services/usuario_service.py:51-54, src/services/pedido_service.py:53 |
| 5 | LOW | AP09 | AdminModel importa a fábrica de conexão em vez de recebê-la | src/models/admin_model.py:4, src/models/admin_model.py:43 |
| 6 | LOW | AP14 | Conversão para inteiro duplicada | src/services/pedido_service.py:9-17, src/services/produto_service.py:18-24 |
| 7 | LOW | AP16 | Erro do health check tratado no controller | src/controllers/admin_controller.py:4, src/controllers/admin_controller.py:25-29 |
| 8 | LOW | AP19 | Papel, status e intervalo como literais | src/database.py:33, src/database.py:39, src/database.py:67, src/database.py:93, src/database.py:98, src/models/domain.py:15 |
| 9 | LOW | AP21 | Coluna `ativo` sem uso | src/database.py:25 |

## Findings

### 1. [MEDIUM] AP10 — Schema sem chaves estrangeiras nem restrições
File: src/database.py:18-49, src/database.py:73-76
Evidence: `usuario_id INTEGER,` (linha 38), `pedido_id INTEGER,` e `produto_id INTEGER,` (linhas 45-46), sem `REFERENCES`; `connect()` não executa `PRAGMA foreign_keys = ON`. `PRAGMA foreign_key_list` devolve vazio para `pedidos` e `itens_pedido`.
Description: As relações entre as tabelas só existem no código da aplicação. Também não há `NOT NULL` nem `CHECK` (ex.: `estoque >= 0`). Severidade ajustada de HIGH para MEDIUM: nenhum fluxo atual gera órfãos. A criação de pedido é transacional (src/models/pedido_model.py:24-41), a exclusão de produto vendido é bloqueada (src/models/produto_model.py:62-66, testado: 409) e o reset apaga os filhos antes dos pais (src/models/admin_model.py:8).
Impact: Um novo `DELETE`, um script de manutenção ou uma edição manual pode deixar pedidos e itens órfãos sem que o banco recuse.
Recommendation: Declarar `REFERENCES ... ON DELETE RESTRICT`, `NOT NULL` e `CHECK` no schema; ligar `PRAGMA foreign_keys = ON` em `connect()`; migrar bancos existentes recriando as tabelas, porque `CREATE TABLE IF NOT EXISTS` não altera as antigas (playbook T10).

### 2. [MEDIUM] AP15 — Entrada sem limite de tamanho causa 500
File: src/services/pedido_service.py:31-43, src/models/produto_model.py:18-19, src/models/produto_model.py:24-26, src/services/produto_service.py:77-78, src/app.py:33-38
Evidence: `marcadores = ", ".join("?" for _ in ids)` cria um parâmetro SQL por produto distinto; `params += [f"%{termo}%", f"%{termo}%"]` usa o termo sem limite; `app.config.update(...)` não define `MAX_CONTENT_LENGTH`.
Description: Não há máximo de itens por pedido, de tamanho do termo de busca, da descrição do produto ou do corpo da requisição. Testado: pedido com 33.000 produtos distintos responde 500 (com 32.000 responde 400); `GET /produtos/busca` com `q` de 50.001 caracteres responde 500; descrição de 5 MB é gravada com 201.
Impact: Cliente recebe 500 onde caberia 400. A busca é pública e o pedido só exige login, então qualquer pessoa consegue provocar os erros e encher o log de tracebacks. Corpos grandes consomem memória e disco.
Recommendation: Definir `MAX_CONTENT_LENGTH` via settings; limitar quantidade de itens, tamanho do termo e da descrição com constantes em `domain.py`, respondendo 400 (playbook T15 e T13).

### 3. [MEDIUM] AP15 — Valores sem sentido aceitos
File: src/services/produto_service.py:83-90, src/services/usuario_service.py:33-41, src/services/pedido_service.py:61
Evidence: `if preco < 0:` é o único limite de valor do preço; `if len(nome) < domain.NOME_PRODUTO_MIN:` conta espaços; `if not nome or not email or not senha:` aceita nome em branco e qualquer senha não vazia.
Description: Preço não tem teto, nomes só com espaços passam e a senha não tem tamanho mínimo. Testado: produto com nome de dois espaços, usuário com nome de três espaços e senha `1` foram criados com 201. Um produto de preço `1e308`, com 10 unidades pedidas, gera `"total": Infinity`; depois disso `/relatorios/vendas` devolve `Infinity` e `NaN`. Só o admin consegue cadastrar esse preço.
Impact: `Infinity` e `NaN` não são JSON válido e quebram o cliente; o pedido fica gravado e contamina o relatório. Senhas triviais facilitam a invasão de contas.
Recommendation: Definir preço máximo e recusar total não finito; aplicar `strip()` antes de validar nomes; exigir tamanho mínimo de senha em novos cadastros; colocar os limites em `domain.py` (playbook T15 e T13).

### 4. [MEDIUM] AP15 — Regras de entrada inconsistentes
File: src/models/produto_model.py:24-35, src/models/usuario_model.py:26-29, src/services/usuario_service.py:37, src/services/usuario_service.py:51-54, src/services/pedido_service.py:53
Evidence: `if preco_max:` (linha 33) ignora zero; `WHERE email = ?` no login contra `lower(email) = lower(?)` no cadastro (src/models/usuario_model.py:36); `email = email.strip()` só no cadastro; `not isinstance(quantidade, int)`.
Description: A mesma entrada é tratada de formas diferentes conforme a rota. Testado: `preco_max=0` devolve todos os produtos, enquanto `preco_max=0.01` não devolve nenhum; conta criada como `Mix@x.co` não entra com `mix@x.co` (401), embora esse e-mail seja recusado como já cadastrado; `q=%` e `q=_` devolvem o catálogo inteiro, porque os curingas do `LIKE` não são escapados; `quantidade: 2.0` é recusada, mas `estoque: 50.0` e `produto_id: 1.0` são aceitos.
Impact: Busca com resultado errado e usuário legítimo sem conseguir entrar nem se cadastrar de novo.
Recommendation: Comparar os filtros com `is not None`; usar a mesma normalização de e-mail no cadastro e no login; escapar `%`, `_` e o caractere de escape com `LIKE ? ESCAPE`; adotar uma regra única para inteiros (playbook T15).

### 5. [LOW] AP09 — AdminModel importa a fábrica de conexão em vez de recebê-la
File: src/models/admin_model.py:4, src/models/admin_model.py:43
Evidence: `conn = database.connect_readonly(self.database_path, tempo_max)`
Description: `get_db` chega pelo construtor, mas a conexão do console SQL é obtida importando o módulo `database`. Severidade ajustada de HIGH para LOW: é um único ponto, o caminho do banco já é injetado e não há conexão global compartilhada.
Impact: Testar o console com uma conexão falsa exige substituir a função do módulo.
Recommendation: Receber a fábrica da conexão somente leitura no construtor, montada em `create_app()` (playbook T7).

### 6. [LOW] AP14 — Conversão para inteiro duplicada
File: src/services/pedido_service.py:9-17, src/services/produto_service.py:18-24
Evidence: `if isinstance(valor, float) and valor.is_integer(): valor = int(valor)` seguido da mesma checagem de `bool`, tipo e `INTEIRO_MAX` nos dois arquivos.
Description: `_id_inteiro` e `_estoque` repetem a regra; a primeira só acrescenta a leitura de texto numérico. Severidade ajustada de MEDIUM para LOW: são duas funções curtas.
Impact: Uma correção em uma cópia pode não chegar à outra.
Recommendation: Extrair um conversor compartilhado e usá-lo também para `quantidade`, o que resolve parte do finding 4 (playbook T15).

### 7. [LOW] AP16 — Erro do health check tratado no controller
File: src/controllers/admin_controller.py:4, src/controllers/admin_controller.py:25-29
Evidence: `from src.models.admin_model import BancoIndisponivel` e `except BancoIndisponivel: return jsonify({"status": "erro", ...}), 500`
Description: O controller importa uma exceção da camada de models, pulando o service, e monta a resposta de erro fora do handler central. Severidade ajustada de MEDIUM para LOW: ocorre em uma rota só e a mensagem não expõe detalhes internos.
Impact: Quebra a direção controllers → services → models, e a falha do banco não é registrada no log.
Recommendation: Traduzir a exceção no `AdminService` para um erro de domínio e registrar a causa no log, mantendo o corpo e o status atuais (playbook T6).

### 8. [LOW] AP19 — Papel, status e intervalo como literais
File: src/database.py:33, src/database.py:39, src/database.py:67, src/database.py:93, src/database.py:98, src/models/domain.py:15
Evidence: `senha = admin_password if tipo == "admin" else user_password`; `10_000` no progress handler; `"enviado", "entregue"` sem constante, ao lado de `STATUS_PENDENTE` e `STATUS_APROVADO`.
Description: O papel `admin` não tem constante. Os padrões `'cliente'` e `'pendente'` do schema repetem valores que já existem em `domain.py`.
Impact: Renomear um papel ou status exige procurar textos soltos.
Recommendation: Criar constantes para o papel admin, os status restantes e o intervalo do progress handler (playbook T13).

### 9. [LOW] AP21 — Coluna `ativo` sem uso
File: src/database.py:25
Evidence: `ativo INTEGER DEFAULT 1,`
Description: Nenhuma consulta filtra ou altera `ativo`. O campo só aparece na resposta de `/produtos` por causa do `SELECT *`, sempre com o valor padrão.
Impact: O contrato sugere uma desativação que não existe. Como produto vendido não pode ser excluído (409), também não há como tirá-lo do catálogo.
Recommendation: Usar a coluna para desativar produtos vendidos ou, se isso não for desejado, documentar o campo como reservado. Removê-lo mudaria o contrato HTTP. Não há transformação específica no playbook.

## Deprecated APIs
Nenhuma encontrada para Python 3.12.10 e Flask 3.1.1. A busca pelos padrões do catálogo não teve ocorrências, e a app subiu e respondeu às chamadas de teste com `python -W error`.

## Endpoint inventory (contrato a preservar)
| Method | Route | Handler |
|---|---|---|
| GET | / | src/controllers/admin_controller.py:11 |
| GET | /health | src/controllers/admin_controller.py:25 |
| GET | /produtos | src/controllers/produto_controller.py:25 |
| GET | /produtos/busca | src/controllers/produto_controller.py:31 |
| GET | /produtos/<produto_id> | src/controllers/produto_controller.py:28 |
| POST | /produtos (admin) | src/controllers/produto_controller.py:41 |
| PUT | /produtos/<produto_id> (admin) | src/controllers/produto_controller.py:45 |
| DELETE | /produtos/<produto_id> (admin) | src/controllers/produto_controller.py:49 |
| GET | /usuarios (admin) | src/controllers/usuario_controller.py:12 |
| GET | /usuarios/<usuario_id> (admin) | src/controllers/usuario_controller.py:15 |
| POST | /usuarios | src/controllers/usuario_controller.py:18 |
| POST | /login | src/controllers/usuario_controller.py:25 |
| POST | /pedidos (login) | src/controllers/pedido_controller.py:11 |
| GET | /pedidos (admin) | src/controllers/pedido_controller.py:18 |
| GET | /pedidos/usuario/<usuario_id> (admin) | src/controllers/pedido_controller.py:21 |
| PUT | /pedidos/<pedido_id>/status (admin) | src/controllers/pedido_controller.py:24 |
| GET | /relatorios/vendas (admin) | src/controllers/pedido_controller.py:29 |
| POST | /admin/reset-db (admin) | src/controllers/admin_controller.py:31 |
| POST | /admin/query (admin) | src/controllers/admin_controller.py:35 |

Total: 9 findings
================================
Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
