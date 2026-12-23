"""Composition root: monta config, banco, models, services, controllers e rotas."""
import logging
from functools import partial
from types import SimpleNamespace

from flask import Flask
from flask_cors import CORS

from src import console_sql, database
from src.config.settings import Settings
from src.controllers.admin_controller import AdminController
from src.controllers.pedido_controller import PedidoController
from src.controllers.produto_controller import ProdutoController
from src.controllers.usuario_controller import UsuarioController
from src.middlewares.error_handler import register_error_handlers
from src.models.admin_model import AdminModel
from src.models.pedido_model import PedidoModel
from src.models.produto_model import ProdutoModel
from src.models.usuario_model import UsuarioModel
from src.services.admin_service import AdminService
from src.services.notification_service import NotificationService
from src.services.pedido_service import PedidoService
from src.services.produto_service import ProdutoService
from src.services.token_service import TokenService
from src.services.usuario_service import UsuarioService
from src.views.routes import register_routes


def create_app(settings=None):
    settings = settings or Settings()
    logging.basicConfig(level=settings.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=settings.SECRET_KEY,
        DEBUG=settings.DEBUG,
        MAX_CONTENT_LENGTH=settings.MAX_CONTENT_LENGTH,
        DATABASE_PATH=settings.DATABASE_PATH,
        ADMIN_TOKEN=settings.ADMIN_TOKEN,
    )
    if settings.CORS_ORIGINS:
        CORS(app, origins=settings.CORS_ORIGINS)
    database.init_app(app, settings)

    produtos = ProdutoModel(database.get_db)
    usuarios = UsuarioModel(database.get_db)
    pedidos = PedidoModel(database.get_db)

    tokens = TokenService(settings.SECRET_KEY, settings.TOKEN_MAX_AGE)
    app.extensions["tokens"] = tokens

    admin = AdminModel(database.get_db, partial(console_sql.connect_readonly, settings.DATABASE_PATH))

    controllers = SimpleNamespace(
        produtos=ProdutoController(ProdutoService(produtos)),
        usuarios=UsuarioController(UsuarioService(usuarios), tokens),
        pedidos=PedidoController(PedidoService(pedidos, produtos, usuarios, NotificationService())),
        admin=AdminController(AdminService(admin, settings)),
    )

    app.extensions["settings"] = settings
    register_routes(app, controllers)
    register_error_handlers(app)
    return app
