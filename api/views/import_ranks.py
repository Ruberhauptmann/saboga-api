from typing import ClassVar

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.parsers import FileUploadParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import serializers
from ..uploads.bgg_zip import BggZipError, import_ranks, parse_bgg_ranks_zip
from api.logger import configure_logger

logger = configure_logger()

MAX_UPLOAD_BYTES = 256 * 1024 * 1024  # the BGG dump zip is ~40 MB


class BggRanksImportView(APIView):
    """Upload the BoardGameGeek ranks data dump as a zip archive.

    Parses ``boardgames_ranks.csv`` and upserts bgg_id, name, rank,
    geek rating, average rating and year for every game. The XML API
    scraper can then fill in the remaining fields, and ``build_graphs``
    can run on the refreshed catalog.

    The endpoint is unauthenticated; instead of a token it strictly
    validates the upload: it must be a zip containing a
    ``boardgames_ranks*.csv`` with the expected columns, at least 100
    usable rows and a low malformed-row ratio, and it is imported in a
    single transaction. Unranked games (rank 0) are skipped unless
    ``include_unranked=true``.
    """

    parser_classes: ClassVar[list[type]] = [MultiPartParser, FileUploadParser]

    @extend_schema(
        operation_id="import_bgg_ranks",
        request={
            "multipart/form-data": {
                "type": "object",
                "properties": {"file": {"type": "string", "format": "binary"}},
                "required": ["file"],
            }
        },
        parameters=[
            OpenApiParameter(
                name="include_unranked",
                type=str,
                location=OpenApiParameter.QUERY,
                enum=["true", "false"],
                description="Also import games without a rank (rank 0)",
            )
        ],
        responses=serializers.ImportSummarySerializer,
    )
    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            return Response(
                {"detail": "Multipart field 'file' is required."}, status=400
            )
        if upload.size > MAX_UPLOAD_BYTES:
            return Response(
                {"detail": "File exceeds the 256 MB upload limit."}, status=413
            )

        include_unranked = (
            request.query_params.get("include_unranked", "false").lower() == "true"
        )

        try:
            result = parse_bgg_ranks_zip(
                upload.read(), include_unranked=include_unranked
            )
        except BggZipError as exc:
            return Response({"detail": str(exc)}, status=400)

        summary = import_ranks(result)
        return Response(summary, status=201)
