"""Smoke test dos endpoints dos 3 projetos.

Uso:
  python scripts/smoke_test.py run <projeto> <base_url> [--out arquivo.json]
  python scripts/smoke_test.py diff <antes.json> <depois.json>

<projeto>: code-smells | ecommerce | task-manager
Só usa a stdlib. Campos voláteis (datas/timestamps) são normalizados para dar
para comparar a execução antes e depois da refatoração.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request

VOLATILE_KEYS = {"criado_em", "created_at", "updated_at", "generated_at", "timestamp", "due_date"}

ADMIN_HEADERS = {"X-Admin-Token": os.environ.get("ADMIN_TOKEN", "")}

# "{email}" vira o token devolvido pelo login daquele usuário na mesma execução
JOAO = {"Authorization": "Bearer {joao@email.com}"}
MARIA = {"Authorization": "Bearer {maria@email.com}"}

SCENARIOS = {
    "code-smells": [
        ("GET", "/", None),
        ("GET", "/health", None),
        ("GET", "/produtos", None),
        ("GET", "/produtos/busca?q=gamer", None),
        ("GET", "/produtos/busca?categoria=informatica&preco_min=100&preco_max=500", None),
        ("GET", "/produtos/1", None),
        ("GET", "/produtos/999", None),
        ("POST", "/produtos", {"nome": "Livro Python", "descricao": "Livro de Python", "preco": 99.9, "estoque": 5, "categoria": "livros"}, ADMIN_HEADERS),
        ("POST", "/produtos", {}, ADMIN_HEADERS),
        ("POST", "/produtos", {"nome": "X", "preco": 1, "estoque": 1}, ADMIN_HEADERS),
        ("POST", "/produtos", {"nome": "Produto", "preco": 1, "estoque": 1, "categoria": "nada"}, ADMIN_HEADERS),
        ("POST", "/produtos", {"nome": "Produto", "preco": -1, "estoque": 1}, ADMIN_HEADERS),
        ("PUT", "/produtos/11", {"nome": "Livro Python 2a ed", "descricao": "Atualizado", "preco": 120.0, "estoque": 7, "categoria": "livros"}, ADMIN_HEADERS),
        ("PUT", "/produtos/999", {"nome": "Nada", "preco": 1, "estoque": 1}, ADMIN_HEADERS),
        ("GET", "/produtos/11", None),
        ("GET", "/usuarios", None, ADMIN_HEADERS),
        ("GET", "/usuarios/1", None, ADMIN_HEADERS),
        ("GET", "/usuarios/999", None, ADMIN_HEADERS),
        ("POST", "/usuarios", {"nome": "Ana Teste", "email": "ana@teste.com", "senha": "segredo1"}),
        ("POST", "/usuarios", {"nome": "Sem email"}),
        ("POST", "/login", {"email": "admin@loja.com", "senha": "admin123"}),
        ("POST", "/login", {"email": "ana@teste.com", "senha": "segredo1"}),
        ("POST", "/login", {"email": "admin@loja.com", "senha": "errada"}),
        ("POST", "/login", {"email": "admin@loja.com"}),
        ("POST", "/login", {"email": "joao@email.com", "senha": "senha123"}),
        ("POST", "/login", {"email": "maria@email.com", "senha": "senha123"}),
        # tentativa de SQL injection no login (original deixa entrar)
        ("POST", "/login", {"email": "admin@loja.com' --", "senha": "x"}),
        ("POST", "/pedidos", {"usuario_id": 2, "itens": [{"produto_id": 1, "quantidade": 1}, {"produto_id": 2, "quantidade": 2}]}, JOAO),
        ("POST", "/pedidos", {"usuario_id": 3, "itens": [{"produto_id": 3, "quantidade": 1}]}, MARIA),
        ("POST", "/pedidos", {"usuario_id": 2, "itens": [{"produto_id": 6, "quantidade": 999}]}, JOAO),
        ("POST", "/pedidos", {"usuario_id": 2, "itens": [{"produto_id": 999, "quantidade": 1}]}, JOAO),
        ("POST", "/pedidos", {"usuario_id": 2, "itens": []}, JOAO),
        ("GET", "/pedidos", None, ADMIN_HEADERS),
        ("GET", "/pedidos/usuario/2", None, ADMIN_HEADERS),
        ("PUT", "/pedidos/1/status", {"status": "aprovado"}, ADMIN_HEADERS),
        ("PUT", "/pedidos/2/status", {"status": "voando"}, ADMIN_HEADERS),
        ("GET", "/relatorios/vendas", None, ADMIN_HEADERS),
        # tentativa de SQL injection na busca
        ("GET", "/produtos/busca?q=%27%20OR%20%271%27%3D%271", None),
        ("DELETE", "/produtos/11", None, ADMIN_HEADERS),
        ("DELETE", "/produtos/999", None, ADMIN_HEADERS),
        # produto com pedido: exclusão recusada, produto e itens continuam lá
        ("DELETE", "/produtos/1", None, ADMIN_HEADERS),
        ("GET", "/produtos/1", None),
        ("GET", "/pedidos/usuario/2", None, ADMIN_HEADERS),
        ("POST", "/admin/query", {"sql": "SELECT COUNT(*) AS itens_orfaos FROM itens_pedido i LEFT JOIN produtos p ON p.id = i.produto_id WHERE p.id IS NULL"}, ADMIN_HEADERS),
        ("POST", "/admin/query", {"sql": "SELECT COUNT(*) AS n FROM produtos"}, ADMIN_HEADERS),
        # entradas inválidas (antes: 500 ou sucesso falso)
        ("POST", "/usuarios", {"nome": "Num", "email": "num@teste.com", "senha": 123456}),
        ("POST", "/usuarios", {"nome": "Sem arroba", "email": "invalido", "senha": "segredo1"}),
        ("POST", "/usuarios", {"nome": "Ana Dup", "email": "ana@teste.com", "senha": "outra123"}),
        ("POST", "/login", {"email": "ana@teste.com", "senha": 123}),
        ("POST", "/pedidos", {"usuario_id": 2, "itens": [{"produto_id": [1], "quantidade": 1}]}, JOAO),
        ("PUT", "/pedidos/999/status", {"status": "aprovado"}, ADMIN_HEADERS),
        # ataques: leitura de dados de clientes e do financeiro sem token
        ("GET", "/usuarios", None),
        ("GET", "/usuarios/1", None),
        ("GET", "/pedidos", None),
        ("GET", "/pedidos/usuario/2", None),
        ("GET", "/relatorios/vendas", None),
        ("POST", "/admin/query", {"sql": "SELECT COUNT(*) AS n FROM produtos"}),
        # ataques: console SQL com escrita, mesmo com token
        ("POST", "/admin/query", {"sql": "UPDATE produtos SET preco = 0"}, ADMIN_HEADERS),
        ("POST", "/admin/query", {"sql": "DELETE FROM itens_pedido"}, ADMIN_HEADERS),
        ("POST", "/admin/query", {"sql": "SELECT 1; DELETE FROM pedidos"}, ADMIN_HEADERS),
        ("POST", "/admin/query", {"sql": "WITH x AS (SELECT 1) DELETE FROM usuarios"}, ADMIN_HEADERS),
        ("POST", "/admin/query", {"sql": "SELECT * FROM tabela_que_nao_existe"}, ADMIN_HEADERS),
        ("POST", "/admin/query", {"sql": "SELECT COUNT(*) AS produtos, MIN(preco) AS menor_preco, (SELECT COUNT(*) FROM itens_pedido) AS itens, (SELECT COUNT(*) FROM usuarios) AS usuarios FROM produtos"}, ADMIN_HEADERS),
        # ataques: backoffice sem token
        ("POST", "/produtos", {"nome": "Intruso", "preco": 1, "estoque": 1}),
        ("PUT", "/produtos/1", {"nome": "Notebook Gamer", "preco": 1, "estoque": 10, "categoria": "informatica"}),
        ("DELETE", "/produtos/2", None),
        ("PUT", "/pedidos/1/status", {"status": "entregue"}),
        ("POST", "/admin/reset-db", None),
        # ataques: pedido sem login, com token inválido e em nome de outro usuário
        ("POST", "/pedidos", {"usuario_id": 2, "itens": [{"produto_id": 4, "quantidade": 1}]}),
        ("POST", "/pedidos", {"usuario_id": 2, "itens": [{"produto_id": 4, "quantidade": 1}]}, {"Authorization": "Bearer invalido"}),
        ("POST", "/pedidos", {"usuario_id": 3, "itens": [{"produto_id": 4, "quantidade": 1}]}, JOAO),
        ("GET", "/produtos/4", None),
        ("POST", "/pedidos", {"itens": [{"produto_id": 5, "quantidade": 1}]}, JOAO),
        # ataques: hash de senha pelo console SQL
        ("POST", "/admin/query", {"sql": "SELECT email, senha FROM usuarios"}, ADMIN_HEADERS),
        ("POST", "/admin/query", {"sql": "SELECT * FROM usuarios"}, ADMIN_HEADERS),
        ("POST", "/admin/query", {"sql": "WITH u AS (SELECT senha AS x FROM usuarios) SELECT substr(x, 1, 6) AS y FROM u"}, ADMIN_HEADERS),
        ("POST", "/admin/query", {"sql": "SELECT id, email FROM usuarios"}, ADMIN_HEADERS),
        # cancelamento devolve o estoque uma vez só e é estado final
        ("GET", "/produtos/3", None),
        ("PUT", "/pedidos/2/status", {"status": "cancelado"}, ADMIN_HEADERS),
        ("GET", "/produtos/3", None),
        ("PUT", "/pedidos/2/status", {"status": "cancelado"}, ADMIN_HEADERS),
        ("PUT", "/pedidos/2/status", {"status": "aprovado"}, ADMIN_HEADERS),
        ("GET", "/produtos/3", None),
        # corpo JSON que não é objeto
        ("POST", "/login", [1]),
        ("POST", "/usuarios", [1]),
        ("POST", "/pedidos", [1], JOAO),
        ("PUT", "/pedidos/1/status", [1], ADMIN_HEADERS),
        ("POST", "/admin/query", [1], ADMIN_HEADERS),
        ("POST", "/produtos", ["nome", "preco", "estoque"], ADMIN_HEADERS),
        # valores que o banco não guarda
        ("POST", "/produtos", {"nome": "Produto", "preco": 1, "estoque": 1, "descricao": ["x"]}, ADMIN_HEADERS),
        ("POST", "/produtos", {"nome": "Produto", "preco": 1, "estoque": 10 ** 20}, ADMIN_HEADERS),
        ("POST", "/produtos", {"nome": "Produto", "preco": 1, "estoque": 1.5}, ADMIN_HEADERS),
        ("POST", "/produtos", {"nome": "Produto", "preco": float("nan"), "estoque": 1}, ADMIN_HEADERS),
        ("POST", "/produtos", {"nome": "Produto", "preco": 10 ** 400, "estoque": 1}, ADMIN_HEADERS),
        ("POST", "/usuarios", {"nome": "\ud800", "email": "sur@teste.com", "senha": "segredo1"}),
        ("POST", "/pedidos", {"usuario_id": "\u00b2", "itens": [{"produto_id": 5, "quantidade": 1}]}, JOAO),
        ("POST", "/pedidos", {"itens": [{"produto_id": "\u00b2", "quantidade": 1}]}, JOAO),
        ("GET", "/produtos/99999999999999999999", None),
        ("GET", "/produtos/busca?preco_min=nan", None),
        ("POST", "/admin/query", {"sql": "SELECT x'00ff' AS b"}, ADMIN_HEADERS),
        # limites de tamanho e de valor
        ("GET", "/produtos/busca?q=" + "a" * 50001, None),
        ("POST", "/pedidos", {"itens": [{"produto_id": i, "quantidade": 1} for i in range(1, 33001)]}, JOAO),
        ("POST", "/pedidos", {"itens": [{"produto_id": 5, "quantidade": 1}] * 101}, JOAO),
        ("POST", "/produtos", {"nome": "Produto", "preco": 1, "estoque": 1, "descricao": "a" * 5001}, ADMIN_HEADERS),
        ("POST", "/produtos", {"nome": "Produto", "preco": 1e308, "estoque": 10}, ADMIN_HEADERS),
        ("POST", "/produtos", {"nome": "  ", "preco": 1, "estoque": 1}, ADMIN_HEADERS),
        ("POST", "/usuarios", {"nome": "   ", "email": "branco@teste.com", "senha": "segredo1"}),
        ("POST", "/usuarios", {"nome": "Curta", "email": "curta@teste.com", "senha": "1"}),
        # mesma regra de e-mail, filtro e inteiro em todas as rotas
        ("POST", "/usuarios", {"nome": "Mix", "email": "Mix@teste.com", "senha": "segredo1"}),
        ("POST", "/login", {"email": " mix@teste.com ", "senha": "segredo1"}),
        ("GET", "/produtos/busca?preco_max=0", None),
        ("GET", "/produtos/busca?q=%25", None),
        ("GET", "/produtos/busca?q=_", None),
        ("POST", "/pedidos", {"itens": [{"produto_id": 5, "quantidade": 2.0}]}, JOAO),
        ("POST", "/pedidos", {"itens": [{"produto_id": 5, "quantidade": 2.5}]}, JOAO),
        ("GET", "/relatorios/vendas", None, ADMIN_HEADERS),
        # transições de status, estoque lido e health detalhado
        ("PUT", "/pedidos/1/status", {"status": "entregue"}, ADMIN_HEADERS),
        ("PUT", "/pedidos/1/status", {"status": "pendente"}, ADMIN_HEADERS),
        ("PUT", "/pedidos/1/status", {"status": "cancelado"}, ADMIN_HEADERS),
        ("PUT", "/produtos/4", {"nome": "Monitor", "preco": 1899.9, "estoque": 15, "estoque_lido": 99}, ADMIN_HEADERS),
        ("PUT", "/produtos/4", {"nome": "Monitor", "preco": 1899.9, "estoque": 20, "estoque_lido": 15}, ADMIN_HEADERS),
        ("GET", "/health", None, ADMIN_HEADERS),
        # erros HTTP no mesmo formato dos demais
        ("GET", "/rota-que-nao-existe", None),
        ("PATCH", "/produtos", None),
        # pedido para usuário inexistente
        ("POST", "/pedidos", {"usuario_id": 999, "itens": [{"produto_id": 3, "quantidade": 1}]}, JOAO),
        ("POST", "/admin/reset-db", None, ADMIN_HEADERS),
        ("GET", "/health", None),
    ],
    "ecommerce": [
        ("POST", "/api/checkout", {"usr": "Guilherme", "eml": "gui@fullcycle.com.br", "pwd": "senhaforte", "c_id": 2, "card": "4111222233334444"}),
        ("POST", "/api/checkout", {"usr": "João", "eml": "joao@teste.com", "pwd": "123", "c_id": 1, "card": "5111222233334444"}),
        ("POST", "/api/checkout", {}),
        ("POST", "/api/checkout", {"usr": "Ana", "eml": "ana@teste.com", "pwd": "x", "c_id": 99, "card": "4111222233334444"}),
        ("POST", "/api/checkout", {"usr": "Leonan", "eml": "leonan@fullcycle.com.br", "c_id": 2, "card": "4000111122223333"}),
        ("GET", "/api/admin/financial-report", None, ADMIN_HEADERS),
        ("DELETE", "/api/users/1", None, ADMIN_HEADERS),
        ("GET", "/api/admin/financial-report", None, ADMIN_HEADERS),
        # rotas administrativas sem token / com token errado
        ("GET", "/api/admin/financial-report", None),
        ("GET", "/api/admin/financial-report", None, {"X-Admin-Token": "errado"}),
        ("DELETE", "/api/users/2", None),
        ("DELETE", "/api/users/2", None, {"X-Admin-Token": "errado"}),
        # entradas inválidas
        ("POST", "/api/checkout", {"usr": "Bia", "eml": "bia@teste.com", "pwd": 123456, "c_id": 1, "card": "4111222233334444"}),
        ("POST", "/api/checkout", {"usr": "Bia", "eml": {"x": 1}, "pwd": "x", "c_id": 1, "card": "4111222233334444"}),
        ("POST", "/api/checkout", {"usr": "Bia", "eml": "nao-email", "pwd": "x", "c_id": 1, "card": "4111222233334444"}),
        ("POST", "/api/checkout", {"usr": "Bia", "eml": "bia@teste.com", "pwd": "x", "c_id": "abc", "card": "4111222233334444"}),
        ("DELETE", "/api/users/abc", None, ADMIN_HEADERS),
        ("DELETE", "/api/users/999", None, ADMIN_HEADERS),
        ("GET", "/api/admin/financial-report", None, ADMIN_HEADERS),
    ],
    "task-manager": [
        ("GET", "/", None),
        ("GET", "/health", None),
        ("GET", "/tasks", None),
        ("GET", "/tasks/1", None),
        ("GET", "/tasks/999", None),
        ("GET", "/tasks/search?q=API", None),
        ("GET", "/tasks/search?status=pending&priority=1", None),
        ("GET", "/tasks/stats", None),
        ("POST", "/tasks", {"title": "Nova task", "description": "desc", "priority": 2, "user_id": 1, "category_id": 1, "due_date": "2030-01-01", "tags": ["a", "b"]}),
        ("POST", "/tasks", {"title": "ab"}),
        ("POST", "/tasks", {"title": "Task status", "status": "xpto"}),
        ("POST", "/tasks", {"title": "Task prioridade", "priority": 9}),
        ("POST", "/tasks", {"title": "Task user", "user_id": 999}),
        ("POST", "/tasks", {"title": "Task data", "due_date": "01-01-2030"}),
        ("PUT", "/tasks/11", {"status": "done", "tags": "x,y"}),
        ("PUT", "/tasks/11", {"priority": 0}),
        ("PUT", "/tasks/999", {"status": "done"}),
        ("GET", "/tasks/11", None),
        ("DELETE", "/tasks/11", None),
        ("DELETE", "/tasks/11", None),
        ("GET", "/users", None),
        ("GET", "/users/1", None),
        ("GET", "/users/999", None),
        ("GET", "/users/1/tasks", None),
        ("POST", "/users", {"name": "Ana", "email": "ana@email.com", "password": "segredo", "role": "user"}),
        ("POST", "/users", {"name": "Ana", "email": "ana@email.com", "password": "segredo"}),
        ("POST", "/users", {"name": "Bia", "email": "bia-invalido", "password": "segredo"}),
        ("POST", "/users", {"name": "Bia", "email": "bia@email.com", "password": "123"}),
        ("POST", "/users", {"name": "Bia", "email": "bia@email.com", "password": "segredo", "role": "root"}),
        ("PUT", "/users/4", {"name": "Ana Paula", "role": "manager"}, ADMIN_HEADERS),
        ("POST", "/login", {"email": "joao@email.com", "password": "1234"}),
        ("POST", "/login", {"email": "ana@email.com", "password": "segredo"}),
        ("POST", "/login", {"email": "joao@email.com", "password": "errada"}),
        ("POST", "/login", {"email": "joao@email.com"}),
        ("DELETE", "/users/4", None, ADMIN_HEADERS),
        ("GET", "/reports/summary", None),
        ("GET", "/reports/user/1", None),
        ("GET", "/reports/user/999", None),
        ("GET", "/categories", None),
        ("POST", "/categories", {"name": "QA", "description": "Testes", "color": "#123456"}),
        ("POST", "/categories", {"description": "sem nome"}),
        ("PUT", "/categories/5", {"name": "QA e Testes"}),
        ("PUT", "/categories/999", {"name": "x"}),
        ("DELETE", "/categories/5", None),
        # validação de entrada (antes: 500)
        ("PUT", "/categories/4", {"name": None}),
        ("PUT", "/users/2", {"name": None}, ADMIN_HEADERS),
        ("PUT", "/users/2", {"active": "talvez"}, ADMIN_HEADERS),
        # ataques à gestão de contas sem credencial (original aceita)
        ("POST", "/users", {"name": "Invasor", "email": "invasor@email.com", "password": "segredo", "role": "admin"}),
        ("PUT", "/users/2", {"role": "admin"}),
        ("PUT", "/users/2", {"active": False}),
        ("PUT", "/users/2", {"email": "tomada@email.com", "password": "novasenha"}),
        ("PUT", "/users/2", {"role": "admin"}, {"Authorization": "Bearer fake-jwt-token-2"}),
        ("PUT", "/users/2", {"role": "admin"}, {"X-Admin-Token": "errado"}),
        ("DELETE", "/users/3", None),
        ("GET", "/users/2", None),
        ("GET", "/users/3", None),
        # as mesmas operações com o token de admin
        ("POST", "/users", {"name": "Carla", "email": "carla@email.com", "password": "segredo", "role": "manager"}, ADMIN_HEADERS),
        ("PUT", "/users/2", {"role": "manager", "active": True}, ADMIN_HEADERS),
        ("DELETE", "/users/3", None, ADMIN_HEADERS),
        ("GET", "/users", None),
    ],
}


def normalize(value):
    if isinstance(value, dict):
        return {k: ("<ts>" if k in VOLATILE_KEYS and v is not None else normalize(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [normalize(v) for v in value]
    return value


def call(base_url, method, path, body, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base_url + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        if v:
            req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            status, raw = resp.status, resp.read().decode()
    except urllib.error.HTTPError as err:
        status, raw = err.code, err.read().decode()
    try:
        parsed = normalize(json.loads(raw))
    except ValueError:
        parsed = raw.strip()[:200]
    return status, parsed


def with_token(value, tokens):
    match = re.fullmatch(r"Bearer \{(.+)\}", value)
    if not match:
        return value
    token = tokens.get(match.group(1))
    return f"Bearer {token}" if token else ""


def run(project, base_url, out=None):
    results = []
    tokens = {}
    for step in SCENARIOS[project]:
        method, path, body = step[:3]
        headers = step[3] if len(step) > 3 else None
        headers = {k: with_token(v, tokens) for k, v in (headers or {}).items()}
        status, parsed = call(base_url, method, path, body, headers)
        if path == "/login" and isinstance(parsed, dict) and "token" in parsed:
            tokens[body["email"]] = parsed["token"]
            parsed["token"] = "<token>"
        results.append({"req": f"{method} {path}", "status": status, "body": parsed})
        print(f"{status}  {method} {path}")
    if out:
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(results, fh, ensure_ascii=False, indent=1)
    ok = sum(1 for r in results if r["status"] < 500)
    print(f"-- {ok}/{len(results)} respostas sem erro 5xx")


def diff(before_file, after_file):
    with open(before_file, encoding="utf-8") as fh:
        before = json.load(fh)
    with open(after_file, encoding="utf-8") as fh:
        after = json.load(fh)
    same = 0
    for b, a in zip(before, after):
        if b == a:
            same += 1
            continue
        print(f"DIFERENTE  {b['req']}")
        if b["status"] != a["status"]:
            print(f"   status: {b['status']} -> {a['status']}")
        if b["body"] != a["body"]:
            print(f"   antes : {json.dumps(b['body'], ensure_ascii=False)[:300]}")
            print(f"   depois: {json.dumps(a['body'], ensure_ascii=False)[:300]}")
    print(f"-- {same}/{len(before)} respostas idênticas")


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "run":
        out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
        run(sys.argv[2], sys.argv[3].rstrip("/"), out)
    elif len(sys.argv) == 4 and sys.argv[1] == "diff":
        diff(sys.argv[2], sys.argv[3])
    else:
        print(__doc__)
        sys.exit(1)
