const { parseId } = require('./validators');

function userController(userService) {
  return {
    async remove(req, res) {
      await userService.delete(parseId(req.params.id));
      res.send('Usuário deletado.');
    },
  };
}

module.exports = userController;
