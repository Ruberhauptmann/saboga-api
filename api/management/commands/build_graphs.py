"""Build and store graph snapshots of the current catalog.

Usage:
    python manage.py build_graphs                      # all projections
    python manage.py build_graphs --relation mechanic  # one projection
    python manage.py build_graphs --min-games 3        # prolific entities only
    python manage.py build_graphs --max-nodes 2000     # hard cap on node count
    python manage.py build_graphs --with-heterogeneous
    python manage.py build_graphs --with-cross         # category x mechanic
    python manage.py build_graphs --with-designer-style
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
            "--min-games",
            type=int,
            default=None,
            help=(
                "Exclude entities with fewer games than this "
                f"(per-relation default: {cooccurrence.DEFAULT_MIN_GAMES})"
            ),
        )
        parser.add_argument(
            "--max-nodes",
            type=int,
            default=None,
            help=(
                "Cap the node count, keeping the most connected entities "
                "(default: no cap)"
            ),
        )
        parser.add_argument(
            "--with-heterogeneous",
            action="store_true",
            help="Also build the bipartite game-attribute graph",
        )
        parser.add_argument(
            "--with-cross",
            action="store_true",
            help="Also build the category x mechanic bipartite projection (with lift)",
        )
        parser.add_argument(
            "--with-designer-style",
            action="store_true",
            help=(
                "Also build the designer-style similarity graph "
                "(shared mechanics/categories instead of co-design)"
            ),
        )
        parser.add_argument(
            "--min-shared",
            type=int,
            default=3,
            help="Minimum shared mechanics/categories for designer-style edges "
            "(default: %(default)s)",
        )

    def handle(self, *args, **options):
        relations = (
            [options["relation"]]
            if options["relation"]
            else list(cooccurrence.RELATION_MODELS)
        )
        for relation in relations:
            snapshot = build.build_projection(
                relation,
                options["min_weight"],
                min_games=options["min_games"],
                max_nodes=options["max_nodes"],
            )
            meta = snapshot.meta
            summary = (
                f"{relation}: {meta['node_count']} nodes, "
                f"{meta['edge_count']} edges, "
                f"{len(meta['communities'])} communities, "
                f"modularity={meta.get('modularity')}"
            )
            notes = []
            if meta.get("filtered_by_min_games"):
                notes.append(f"{meta['filtered_by_min_games']} filtered by min-games")
            if meta.get("isolates_removed"):
                notes.append(f"{meta['isolates_removed']} isolates removed")
            if meta.get("truncated"):
                notes.append(
                    f"truncated from {meta['nodes_before_truncation']} nodes"
                )
            if notes:
                summary += f" ({'; '.join(notes)})"
            self.stdout.write(summary)
        if options["with_heterogeneous"]:
            build.build_heterogeneous(options["min_weight"])
            self.stdout.write("heterogeneous: built")
        if options["with_cross"]:
            snapshot = build.build_cross_projection(
                min_weight=1,
                min_games=options["min_games"],
                max_nodes=options["max_nodes"],
            )
            meta = snapshot.meta
            self.stdout.write(
                f"category_mechanic: {meta['node_count']} nodes, "
                f"{meta['edge_count']} edges, "
                f"{len(meta['communities'])} communities"
            )
        if options["with_designer_style"]:
            snapshot = build.build_designer_style(
                min_games=options["min_games"],
                max_nodes=options["max_nodes"],
                min_shared=options["min_shared"],
            )
            meta = snapshot.meta
            self.stdout.write(
                f"designer_style: {meta['node_count']} nodes, "
                f"{meta['edge_count']} edges, "
                f"{len(meta['communities'])} communities"
            )
