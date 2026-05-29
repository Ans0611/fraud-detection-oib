"""Public API for PDF metadata fraud analysis."""

from metadata_analysis.config import AnalysisConfig, default_config
from metadata_analysis.extractor import extract_metadata
from metadata_analysis.models import MetadataAnalysisResponse, MetadataFields, RevisionInfo
from metadata_analysis.revisions import get_pdf_revision_metadata
from metadata_analysis.scorer import calculate_score

__all__ = [
    "analyze_pdf_metadata",
    "MetadataAnalysisResponse",
    "MetadataFields",
    "RevisionInfo",
    "AnalysisConfig",
    "default_config",
]


def analyze_pdf_metadata(
    pdf_path: str,
    config: AnalysisConfig | None = None,
) -> MetadataAnalysisResponse:
    """Run metadata fraud analysis on a PDF and return a scored response."""
    if config is None:
        config = default_config()

    metadata = extract_metadata(pdf_path)
    revisions, grouped_revisions = get_pdf_revision_metadata(pdf_path)
    score, reasoning = calculate_score(metadata, revisions, grouped_revisions, config)

    doc_meta = metadata.get("document_metadata", {})

    revision_entries = []
    for idx, ((_creation, _mod), group) in enumerate(grouped_revisions.items(), start=1):
        first = group[0]["metadata"]
        revision_entries.append(
            RevisionInfo(
                revision_number=idx,
                author=first.get("Author"),
                creator=first.get("Creator"),
                producer=first.get("Producer"),
                creation_date=first.get("CreationDate"),
                mod_date=first.get("ModDate"),
            )
        )

    fields = MetadataFields(
        author=doc_meta.get("author"),
        creator=doc_meta.get("creator"),
        producer=doc_meta.get("producer"),
        creation_date=doc_meta.get("creation_date"),
        mod_date=doc_meta.get("modification_date"),
        revisions=revision_entries,
    )

    return MetadataAnalysisResponse(
        score=score,
        metadata_fields=fields,
        reasoning=reasoning,
    )
