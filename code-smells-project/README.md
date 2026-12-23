# code-smells-project

API de E-commerce em Python/Flask usada como entrada do desafio `refactor-arch`, já refatorada para MVC.

## Como rodar

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                    # ou: PORT=5101 python app.py
```

A aplicação sobe em `http://127.0.0.1:5000` (porta/host via `PORT`/`HOST`). O banco SQLite (`loja.db`) é criado no primeiro boot, com produtos e usuários de exemplo.

Variáveis de ambiente: ver `.env.example`.

- **Contas de exemplo:** a senha vem de `SEED_ADMIN_PASSWORD` (conta `admin@loja.com`) e `SEED_USER_PASSWORD` (clientes de exemplo), gravada com hash. Sem essas variáveis as contas são criadas sem senha e não conseguem fazer login. O seed só roda com o banco vazio.
- **CORS:** desligado por padrão; para liberar um front em outra origem, defina `CORS_ORIGINS` (lista separada por vírgula).

## Autorização

As rotas da coluna "Admin" exigem o header `X-Admin-Token` igual a `ADMIN_TOKEN`; sem o header (ou sem `ADMIN_TOKEN` definido) respondem `403 {"erro": "Acesso negado"}`.

| Público | Admin |
|---|---|
| `GET /`, `GET /health` | `POST/PUT/DELETE /produtos` |
| `GET /produtos`, `/produtos/busca`, `/produtos/<id>` | `GET /usuarios`, `GET /usuarios/<id>` |
| `POST /usuarios`, `POST /login` | `GET /pedidos`, `GET /pedidos/usuario/<id>`, `PUT /pedidos/<id>/status` |
| `POST /pedidos` | `GET /relatorios/vendas`, `POST /admin/reset-db`, `POST /admin/query` |

A API não tem sessão de usuário, então dados de clientes e pedidos ficam restritos ao admin.

## Exclusão de produto

`DELETE /produtos/<id>` só apaga produto que nunca foi vendido. Se houver itens de pedido apontando para ele, responde `409 {"erro": "Produto possui pedidos e não pode ser excluído"}` e nada muda, para o histórico de vendas não ficar com itens órfãos.

## Console SQL

`POST /admin/query` é somente leitura: aceita uma única consulta `SELECT` (ou `WITH ... SELECT`), executada numa conexão SQLite aberta em modo read-only. Qualquer outra instrução responde `400`.

```bash
curl -X POST http://127.0.0.1:5000/admin/query \
  -H "X-Admin-Token: $ADMIN_TOKEN" -H "Content-Type: application/json" \
  -d '{"sql": "SELECT COUNT(*) AS n FROM produtos"}'
```

## Estrutura

```
app.py                      # entry point
src/
  app.py                    # create_app(): composition root
  config/settings.py        # configuração via ambiente
  database.py               # conexão por request, schema e seed
  errors.py                 # exceções de domínio
  models/                   # acesso a dados (SQL parametrizado) + constantes de domínio
  services/                 # regras de negócio, transações, notificações
  controllers/              # leitura do request e montagem da resposta
  views/routes.py           # mapa URL -> controller
  middlewares/              # error handler central e auth das rotas admin
```
