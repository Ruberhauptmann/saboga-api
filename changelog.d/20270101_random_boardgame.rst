Added
^^^^^

- New ``GET /boardgames/random/`` endpoint: returns one random boardgame
  from the filtered queryset. Accepts the same query parameters as the
  boardgame list (``players``, ``rating_gte``, ``year_gte``, taxonomy ids,
  ...) and answers 404 when no game matches — handy for picking a game
  night.
