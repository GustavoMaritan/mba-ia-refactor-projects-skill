const crypto = require('crypto');

const KEY_LENGTH = 64;

// scrypt com salt aleatório; formato salvo: "<salt>:<hash>"
function hashPassword(password) {
  // erro sem o valor recebido: a mensagem do crypto ecoaria a senha no log
  if (typeof password !== 'string') throw new TypeError('senha precisa ser texto');
  const salt = crypto.randomBytes(16).toString('hex');
  const hash = crypto.scryptSync(password, salt, KEY_LENGTH).toString('hex');
  return `${salt}:${hash}`;
}

function randomPassword() {
  return crypto.randomBytes(12).toString('base64url');
}

module.exports = { hashPassword, randomPassword };
