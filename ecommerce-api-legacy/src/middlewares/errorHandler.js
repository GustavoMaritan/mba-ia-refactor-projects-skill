const { AppError } = require('../errors');

function errorHandler(logger) {
  // eslint-disable-next-line no-unused-vars
  return (err, req, res, next) => {
    if (err instanceof AppError) return res.status(err.status).send(err.message);
    // erros do body-parser (JSON inválido, corpo grande, charset) são do cliente
    if (err.type === 'entity.parse.failed') return res.status(400).send('Bad Request');
    if (err.expose && err.status >= 400 && err.status < 500) return res.status(err.status).send(err.message);
    logger.error(err);
    res.status(500).send('Erro interno');
  };
}

module.exports = errorHandler;
