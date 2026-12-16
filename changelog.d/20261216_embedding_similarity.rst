Changed
^^^^^^^^

- Graph similarity is now popularity-aware. Weighted projections score
  on ``lift`` (co-occurrence relative to chance) instead of raw weight,
  so ubiquitous entities no longer rank as similar to everything. The
  heterogeneous game-attribute graph uses IDF-weighted Jaccard: shared
  attributes count by ``log(games / attribute frequency)``, so generic
  mechanics weigh less than distinctive ones.
- Similarity requests no longer rebuild the adjacency from the full edge
  list on every call; it is cached per snapshot.
- New ``GET /graphs/heterogeneous/similar/`` behavior: when the snapshot
  carries node2vec embeddings (built automatically with the graph), the
  endpoint returns nearest games in embedding space, capturing
  second-order similarity between games that share no attribute
  directly. Snapshots without embeddings fall back to IDF-weighted
  Jaccard. The heterogeneous graph detail response now includes an
  ``embeddings`` object with 2D "taste map" coordinates per node.

Added
^^^^^

- New dependency: ``gensim`` (embedding build-time computation and
  scoring; random walks and the 2D projection use numpy only, so no
  scikit-learn/node2vec packages and numpy 2.x stays available).
