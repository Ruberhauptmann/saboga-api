Added
^^^^^

- Graph community detection now uses the Leiden algorithm (guarantees
  well-connected communities, unlike Louvain), computed per connected
  component with a fixed seed so snapshots stay reproducible. Snapshots
  record ``community_method`` in ``meta``.
- New overlapping communities via k-clique detection: entities that
  straddle genres appear in several clusters, stored as
  ``overlap_communities`` on nodes and ``meta.overlap_communities`` with
  summaries. Skipped with a note in ``meta`` on very large graphs.
- New ``GET /graphs/{graph_type}/similar/`` endpoint: most similar
  entities to one node. Weighted projections use cosine similarity over
  edge-weight vectors; the heterogeneous game-attribute graph uses
  Jaccard similarity over mechanic/category sets for "if you like this
  game" recommendations.
