"""Build and store graph snapshots of the current catalog.

Usage:
    python manage.py build_graphs                      # all projections
    python manage.py build_graphs --relation mechanic  # one projection
    python manage.py build_graphs --with-heterogeneous
    python manage.py build_graphs --min-weight 5
"""

from api.graphs import cooccurrence, build
from api.logger import configure_logger
from django.core.management.base import BaseCommand

logger = configure_logger()


class Command(BaseCommand):
    help = "Build and store co-occurrence graph snapshots for pattern analysis"

    def add_arguments(self, parser):
        parser.add_argument(
            "--relation",
            choices=sorted(cooccurrence.RELATION_MODELS),
            help="Build only this relation (default: all)",
        )
        parser.add_argument(
            "--min-weight",
            type=int,
            default=cooccurrence.DEFAULT_MIN_WEIGHT,
            help="Minimum number of shared games for an edge (default: %(default)s)",
        )
        parser.add_argument(
            "--with-heterogeneous",
            action="store_true",
            help="Also build the bipartite game-attribute graph",
        )

    def handle(self, *args, **options):
        relations = (
            [options["relation"]]
            if options["relation"]
            else list(cooccurrence.RELATION_MODELS)
        )
        for relation in relations:
            snapshot = build.build_projection(relation, options["min_weight"])
            self.stdout.write(
                f"{relation}: {snapshot.meta['node_count']} nodes, "
                f"{snapshot.meta['edge_count']} edges, "
                f"{len(snapshot.meta['communities'])} communities, "
                f"modularity={snapshot.meta.get('modularity')}"
            )
        if options["with_heterogeneous"]:
            build.build_heterogeneous(options["min_weight"])
            self.stdout.write("heterogeneous: built")
