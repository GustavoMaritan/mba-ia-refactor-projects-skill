from flask import Blueprint

from src.middlewares.auth import admin_required, login_required


def register_routes(app, controllers):
    """Mapa URL -> controller. Os nomes de endpoint são os mesmos da versão anterior.

    Rotas com admin_required exigem o header X-Admin-Token: administração, relatório
    financeiro, dados de clientes/pedidos e escrita no catálogo e no status de pedidos.
    Rotas com login_required exigem o token devolvido pelo /login.
    """
    bp = Blueprint("api", __name__)
    rule = bp.add_url_rule
    admin, produtos, usuarios, pedidos = (
        controllers.admin, controllers.produtos, controllers.usuarios, controllers.pedidos,
    )

    rule("/", "index", admin.index, methods=["GET"])
    rule("/health", "health_check", admin.health, methods=["GET"])

    rule("/produtos", "listar_produtos", produtos.listar, methods=["GET"])
    rule("/produtos/busca", "buscar_produtos", produtos.buscar, methods=["GET"])
    rule("/produtos/<int:id>", "buscar_produto", produtos.buscar_por_id, methods=["GET"])
    rule("/produtos", "criar_produto", admin_required(produtos.criar), methods=["POST"])
    rule("/produtos/<int:id>", "atualizar_produto", admin_required(produtos.atualizar), methods=["PUT"])
    rule("/produtos/<int:id>", "deletar_produto", admin_required(produtos.deletar), methods=["DELETE"])

    rule("/usuarios", "listar_usuarios", admin_required(usuarios.listar), methods=["GET"])
    rule("/usuarios/<int:id>", "buscar_usuario", admin_required(usuarios.buscar_por_id), methods=["GET"])
    rule("/usuarios", "criar_usuario", usuarios.criar, methods=["POST"])
    rule("/login", "login", usuarios.login, methods=["POST"])

    rule("/pedidos", "criar_pedido", login_required(pedidos.criar), methods=["POST"])
    rule("/pedidos", "listar_todos_pedidos", admin_required(pedidos.listar_todos), methods=["GET"])
    rule("/pedidos/usuario/<int:usuario_id>", "listar_pedidos_usuario",
         admin_required(pedidos.listar_por_usuario), methods=["GET"])
    rule("/pedidos/<int:pedido_id>/status", "atualizar_status_pedido",
         admin_required(pedidos.atualizar_status), methods=["PUT"])

    rule("/relatorios/vendas", "relatorio_vendas", admin_required(pedidos.relatorio_vendas), methods=["GET"])

    rule("/admin/reset-db", "reset_database", admin_required(admin.reset_db), methods=["POST"])
    rule("/admin/query", "executar_query", admin_required(admin.executar_query), methods=["POST"])

    app.register_blueprint(bp)
