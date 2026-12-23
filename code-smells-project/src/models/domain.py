"""Constantes de domínio da loja (antes espalhadas como literais)."""

# maior inteiro que o SQLite guarda
INTEIRO_MAX = 2**63 - 1

CATEGORIAS_VALIDAS = ["informatica", "moveis", "vestuario", "geral", "eletronicos", "livros"]
CATEGORIA_PADRAO = "geral"

NOME_PRODUTO_MIN = 2
NOME_PRODUTO_MAX = 200
DESCRICAO_MAX = 5000
PRECO_MAX = 1_000_000
ESTOQUE_MAX = 1_000_000
TERMO_BUSCA_MAX = 200
ITENS_PEDIDO_MAX = 100

STATUS_PENDENTE = "pendente"
STATUS_APROVADO = "aprovado"
STATUS_ENVIADO = "enviado"
STATUS_ENTREGUE = "entregue"
STATUS_CANCELADO = "cancelado"
STATUS_PEDIDO = [STATUS_PENDENTE, STATUS_APROVADO, STATUS_ENVIADO, STATUS_ENTREGUE, STATUS_CANCELADO]
STATUS_INICIAL = STATUS_PENDENTE

# novo status -> de quais status se chega nele; entregue e cancelado são finais
ORIGENS_STATUS = {
    STATUS_PENDENTE: (),
    STATUS_APROVADO: (STATUS_PENDENTE,),
    STATUS_ENVIADO: (STATUS_PENDENTE, STATUS_APROVADO),
    STATUS_ENTREGUE: (STATUS_PENDENTE, STATUS_APROVADO, STATUS_ENVIADO),
    STATUS_CANCELADO: (STATUS_PENDENTE, STATUS_APROVADO),
}

TIPO_ADMIN = "admin"
TIPO_USUARIO_PADRAO = "cliente"

NOME_USUARIO_MAX = 200
EMAIL_MAX = 254
SENHA_MIN = 8

# (faturamento acima de, percentual de desconto), da maior faixa para a menor
FAIXAS_DESCONTO = ((10000, 0.10), (5000, 0.05), (1000, 0.02))
