from flask import Blueprint


def build_report_bp(controller):
    bp = Blueprint('reports', __name__)
    bp.add_url_rule('/', 'index', controller.index, methods=['GET'])
    bp.add_url_rule('/health', 'health', controller.health, methods=['GET'])
    bp.add_url_rule('/reports/summary', 'summary_report', controller.summary, methods=['GET'])
    bp.add_url_rule('/reports/user/<int:user_id>', 'user_report', controller.user, methods=['GET'])
    return bp
