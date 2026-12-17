# task-manager-api

API de Task Manager em Python/Flask usada como entrada do desafio `refactor-arch`, já refatorada para MVC (controllers + services + app factory).

## Como rodar

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python seed.py
python app.py                    # ou: PORT=5103 python app.py  /  flask --app app run
```

A aplicação sobe em `http://127.0.0.1:5000` (porta/host via `PORT`/`HOST`). O `seed.py` recria o banco SQLite (`instance/tasks.db`) com usuários, categorias e tasks de exemplo — rode antes do primeiro boot. Configuração: ver `.env.example` (lido também de um `.env` local).

Para usar as operações administrativas, defina `ADMIN_TOKEN` (ex.: `ADMIN_TOKEN=troque PORT=5103 python app.py`). Defina também `SECRET_KEY` para os tokens do login sobreviverem a um restart.

## Autorização

| Operação | Quem pode |
|---|---|
| `POST /users` com `role` diferente de `user` | admin |
| `PUT /users/<id>` alterando `role` ou `active` | admin |
| `PUT /users/<id>` alterando `name`, `email` ou `password` | o próprio usuário (token do login) ou admin |
| `DELETE /users/<id>` | admin |
| demais rotas | sem credencial |

- **Admin**: header `X-Admin-Token: <ADMIN_TOKEN>`. Sem `ADMIN_TOKEN` configurado, as operações de admin são sempre negadas.
- **Usuário**: `POST /login` devolve `token` (assinado com `SECRET_KEY`, validade `TOKEN_MAX_AGE`); envie como `Authorization: Bearer <token>`.
- Respostas: sem credencial no `PUT /users/<id>` → `401`; credencial sem permissão → `403` (`{"error": ...}`).

```bash
curl -X DELETE http://127.0.0.1:5000/users/3 -H "X-Admin-Token: $ADMIN_TOKEN"
TOKEN=$(curl -s -X POST http://127.0.0.1:5000/login -H "Content-Type: application/json" \
  -d '{"email":"maria@email.com","password":"abcd"}' | python -c "import sys,json;print(json.load(sys.stdin)['token'])")
curl -X PUT http://127.0.0.1:5000/users/2 -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"name":"Maria S."}'
```

CORS fica desligado por padrão; libere origens com `CORS_ORIGINS` (lista separada por vírgula).

## Estrutura

```
app.py                  # create_app(): entry point e composition root
config/settings.py      # configuração via ambiente
database.py             # instância do SQLAlchemy
errors.py               # exceções de domínio
models/                 # entidades ORM + constants.py
services/               # regras de negócio (tasks, users, categories, reports, notificações, token do login)
controllers/            # leitura do request e resposta
routes/                 # blueprints: só mapeiam URL -> controller
middlewares/            # error handler central e autorização (auth.py)
utils/helpers.py        # utilitários (datas UTC, e-mail, cor, percentual)
seed.py
```
