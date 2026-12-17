const { AppError } = require('../errors');

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const CARD_PATTERN = /^\d{12,19}$/;
const ID_PATTERN = /^[1-9]\d*$/;
const MAX_TEXT_LENGTH = 255;

const badRequest = () => new AppError('Bad Request', 400);

const isText = (value) => typeof value === 'string' && value.trim() !== '' && value.length <= MAX_TEXT_LENGTH;

// Inteiro positivo, em número ou texto ("2" também vale, como antes)
function parseId(value) {
  if (!ID_PATTERN.test(String(value))) throw badRequest();
  return Number(value);
}

function parseEmail(value) {
  if (!isText(value) || !EMAIL_PATTERN.test(value)) throw badRequest();
  return value;
}

function parseCard(value) {
  if (typeof value !== 'string' && typeof value !== 'number') throw badRequest();
  const card = String(value);
  if (!CARD_PATTERN.test(card)) throw badRequest();
  return card;
}

// Senha é opcional, mas quando vier precisa ser texto (nunca chega ao hash como outro tipo)
function parseOptionalPassword(value) {
  if (value === undefined || value === null || value === '') return undefined;
  if (!isText(value)) throw badRequest();
  return value;
}

function parseName(value) {
  if (!isText(value)) throw badRequest();
  return value;
}

module.exports = { parseId, parseEmail, parseCard, parseOptionalPassword, parseName, badRequest };
