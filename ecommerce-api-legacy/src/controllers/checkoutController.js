const {
  parseId, parseEmail, parseCard, parseOptionalPassword, parseName, badRequest,
} = require('./validators');

// Os nomes dos campos (usr, eml, pwd, c_id, card) fazem parte do contrato da API.
function parseCheckout(body) {
  const { usr, eml, pwd, c_id: courseId, card } = body || {};
  if (!usr || !eml || !courseId || !card) throw badRequest();
  return {
    name: parseName(usr),
    email: parseEmail(eml),
    password: parseOptionalPassword(pwd),
    courseId: parseId(courseId),
    card: parseCard(card),
  };
}

function checkoutController(checkoutService) {
  return {
    async create(req, res) {
      const enrollmentId = await checkoutService.checkout(parseCheckout(req.body));
      res.status(200).json({ msg: 'Sucesso', enrollment_id: enrollmentId });
    },
  };
}

module.exports = checkoutController;
