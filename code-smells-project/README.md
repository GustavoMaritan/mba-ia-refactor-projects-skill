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
| | `GET /relatorios/vendas`, `POST /admin/reset-db`, `POST /admin/query` |

`POST /pedidos` exige login: o `token` devolvido por `POST /login` vai no header `Authorization: Bearer <token>`. O pedido é criado para o dono do token; `usuario_id` no body é opcional e, se vier diferente, a resposta é `403`. Sem token, ou com token inválido ou vencido, a resposta é `401`.

O token é assinado com `SECRET_KEY` e vale `TOKEN_MAX_AGE` segundos (padrão 8 h). Defina `SECRET_KEY` no ambiente: sem ela a chave é aleatória e os tokens param de valer quando a API reinicia.

Dados de clientes e pedidos seguem restritos ao admin.

## Exclusão de produto

`DELETE /produtos/<id>` só apaga produto que nunca foi vendido. Se houver itens de pedido apontando para ele, responde `409 {"erro": "Produto possui pedidos e não pode ser excluído"}` e nada muda, para o histórico de vendas não ficar com itens órfãos.

## Pedidos e estoque

Criar o pedido baixa o estoque; mudar o status para `cancelado` devolve as quantidades na mesma transação. O pedido só anda para a frente (`pendente`, `aprovado`, `enviado`, `entregue`, podendo pular etapas) e só pode ser cancelado antes do envio; `entregue` e `cancelado` são finais. Outra troca responde `409`.

Em `PUT /produtos/<id>`, mande `estoque_lido` com o estoque que você leu para não desfazer a baixa de um pedido feito no meio tempo: se o valor mudou, a resposta é `409`. O campo é opcional.

## Limites de entrada

Corpo até `MAX_CONTENT_LENGTH` bytes (padrão 1 MB, acima disso `413`), 100 itens por pedido, busca até 200 caracteres, descrição até 5000, preço e estoque até 1.000.000 e senha com pelo menos 8 caracteres em cadastro novo. Os valores ficam em `src/models/domain.py`.

O campo `ativo` do produto é reservado: aparece na resposta, mas nenhuma regra usa o valor ainda.

`POST /usuarios` e `POST /login` aceitam `TENTATIVAS_POR_MINUTO` chamadas por IP (padrão 30, contadas por processo); acima disso, `429`. As senhas do seed também precisam de 8 caracteres, senão a API não sobe.

`GET /health` mostra contagens e ambiente só com o `X-Admin-Token`.

## Banco já existente

Um `loja.db` criado por versão anterior é migrado no primeiro boot, numa transação só (se falhar, o banco fica como estava). Faça uma cópia do arquivo antes.

- As tabelas ganham chaves estrangeiras, `NOT NULL` e `CHECK`. Preço vazio e estoque negativo viram 0.
- Item de produto apagado passa a apontar para um "Produto removido"; pedido de conta apagada, para um "Usuário removido".
- Item sem pedido, sem valores ou com quantidade zero ou negativa vai para a tabela `itens_pedido_invalidos`.
- E-mail passa a ser único, sem diferenciar maiúsculas. Contas repetidas não são apagadas: a mais antiga fica com o e-mail e as outras recebem o prefixo `duplicado-<id>-`.

## Console SQL

`POST /admin/query` é somente leitura: aceita uma única consulta `SELECT` (ou `WITH ... SELECT`), executada numa conexão SQLite aberta em modo read-only. Qualquer outra instrução responde `400`, assim como ler `usuarios.senha` (inclusive via `SELECT *`), passar de 5 segundos ou devolver mais de 1000 linhas.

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
  database.py               # conexão por request e preparação do banco no boot
  schema.py                 # tabelas e índices
  seed.py                   # dados de exemplo
  console_sql.py            # conexão somente leitura do /admin/query
  migracao.py               # leva bancos antigos para o schema atual
  errors.py                 # exceções de domínio
  models/                   # acesso a dados (SQL parametrizado) + constantes de domínio
  services/                 # regras de negócio, transações, notificações
  controllers/              # leitura do request e montagem da resposta
  views/routes.py           # mapa URL -> controller
  middlewares/              # error handler central auth e limite de tentativas
```
