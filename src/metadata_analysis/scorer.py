"""Weighted fraud scoring based on metadata features."""

from metadata_analysis.config import AnalysisConfig


def calculate_score(
    metadata: dict,
    revisions: list[dict],
    grouped_revisions: dict,
    config: AnalysisConfig,
) -> tuple[float, str]:
    """Evaluate binary fraud features and return (score, reasoning)."""
    features: dict[str, int] = {}
    reasons: list[str] = []

    doc_meta = metadata.get("document_metadata", {})
    creator = (doc_meta.get("creator") or "").lower()
    producer = (doc_meta.get("producer") or "").lower()

    # --- suspicious_tool ---
    suspicious_match = ""
    matched_field = ""
    for tool in config.suspicious_tools:
        if tool in creator:
            suspicious_match = tool
            matched_field = doc_meta.get("creator") or tool
            break
        if tool in producer:
            suspicious_match = tool
            matched_field = doc_meta.get("producer") or tool
            break
    features["suspicious_tool"] = 1 if suspicious_match else 0
    if suspicious_match:
        reasons.append(
            f"Creator/Producer tool '{matched_field}' matches suspicious software list"
        )

    # --- no_metadata ---
    identity_fields = [
        doc_meta.get("author"),
        doc_meta.get("creator"),
        doc_meta.get("producer"),
        doc_meta.get("creation_date"),
        doc_meta.get("modification_date"),
    ]
    all_empty = all(not v for v in identity_fields)
    features["no_metadata"] = 1 if all_empty else 0
    if all_empty:
        reasons.append(
            "No document metadata found (author, creator, producer, dates all missing)"
        )

    # --- creator_mismatch ---
    group_creators = {
        rev["metadata"].get("Creator")
        for revs in grouped_revisions.values()
        for rev in revs
        if rev["metadata"].get("Creator")
    }
    features["creator_mismatch"] = 1 if len(group_creators) > 1 else 0
    if features["creator_mismatch"]:
        reasons.append("Creator tool differs across document revisions")

    # --- producer_mismatch ---
    group_producers = {
        rev["metadata"].get("Producer")
        for revs in grouped_revisions.values()
        for rev in revs
        if rev["metadata"].get("Producer")
    }
    features["producer_mismatch"] = 1 if len(group_producers) > 1 else 0
    if features["producer_mismatch"]:
        reasons.append("Producer tool differs across document revisions")

    # --- creator_producer_mismatch ---
    cp_mismatch = False
    if creator and producer and creator != producer:
        cp_mismatch = True
    features["creator_producer_mismatch"] = 1 if cp_mismatch else 0
    if cp_mismatch:
        reasons.append(
            f"Creator ('{doc_meta.get('creator')}') differs from Producer ('{doc_meta.get('producer')}')"
        )

    # --- date_mismatch ---
    date_mismatch = False
    date_mismatch_reason = ""
    for rev in revisions:
        creation = rev["metadata"].get("CreationDate")
        mod = rev["metadata"].get("ModDate")
        if creation and mod and creation != mod:
            date_mismatch = True
            date_mismatch_reason = "Modification date differs from creation date within a revision"
            break
    if not date_mismatch:
        doc_creation = doc_meta.get("creation_date")
        doc_mod = doc_meta.get("modification_date")
        if doc_creation and doc_mod and doc_creation != doc_mod:
            date_mismatch = True
            date_mismatch_reason = (
                f"Document modification date ({doc_mod}) differs from creation date ({doc_creation})"
            )
    features["date_mismatch"] = 1 if date_mismatch else 0
    if date_mismatch:
        reasons.append(date_mismatch_reason)

    # --- multiple_revisions ---
    n_groups = len(grouped_revisions)
    features["multiple_revisions"] = 1 if n_groups > 1 else 0
    if features["multiple_revisions"]:
        reasons.append(f"Multiple document revisions detected ({n_groups} revision groups)")

    # --- time_gap ---
    creation_dates = [
        rev["metadata"].get("CreationDate")
        for rev in revisions
        if rev["metadata"].get("CreationDate")
    ]
    unique_dates = set(creation_dates)
    features["time_gap"] = 1 if len(unique_dates) > 1 else 0
    if features["time_gap"]:
        reasons.append("Time gap detected between revision timestamps")

    # --- score calculation ---
    total_weight = sum(config.weights.values())
    if total_weight == 0:
        return 0.0, "No metadata fraud indicators detected."

    raw_score = sum(
        config.weights.get(feature, 0) * value
        for feature, value in features.items()
    )
    score = raw_score / total_weight

    reasoning = ". ".join(reasons) if reasons else "No metadata fraud indicators detected."

    return score, reasoning
