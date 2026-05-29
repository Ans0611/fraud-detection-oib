"""CLI entry points for the font_analysis package."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from font_analysis import __version__
from font_analysis.config import load_runtime_config
from font_analysis.models import DocumentRequest, PageModeHint, to_dict
from font_analysis.pipeline import (
    EXIT_CONFIGURATION_ERROR,
    EXIT_FAILURE,
    EXIT_SUCCESS,
    PipelineFailure,
    extract_and_classify,
    score_document,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / ".env"


def load_dotenv(path: Path) -> None:
    """Load simple KEY=VALUE pairs from a local .env file.

    Supports both standard dotenv lines and PowerShell-style
    ``$env:KEY=VALUE`` assignments.
    """

    if not path.is_file():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = _parse_env_line(line)
        if not key:
            continue

        value = value.strip().strip('"').strip("'")
        if key not in os.environ:
            os.environ[key] = value


def _parse_env_line(line: str) -> tuple[str | None, str]:
    """Parse either KEY=VALUE or PowerShell $env:KEY=VALUE syntax."""

    key, value = line.split("=", 1)
    key = key.strip()
    if key.lower().startswith("$env:"):
        key = key[5:].strip()
    return (key or None, value)


def _sanitize_artifact_name(path: Path) -> str:
    """Return a filesystem-safe stem for generated artifacts."""

    return "".join(character if character.isalnum() else "_" for character in path.stem).strip("_") or "document"


def _default_report_dir(pdf_path: Path) -> Path:
    """Return the default artifact directory for scored documents."""

    return REPO_ROOT / "artifacts" / "annotated" / _sanitize_artifact_name(pdf_path)


def _default_annotated_pdf_path(pdf_path: Path, report_dir: Path | None = None) -> Path:
    """Return the default annotated PDF path for a scored document."""

    artifact_dir = report_dir or _default_report_dir(pdf_path)
    safe_stem = _sanitize_artifact_name(pdf_path)
    return artifact_dir / f"{safe_stem}_annotated.pdf"


def create_parser() -> argparse.ArgumentParser:
    """Create the CLI parser."""

    parser = argparse.ArgumentParser(prog="font_analysis", description="PDF font scoring CLI bootstrap")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command")
    score_parser = subparsers.add_parser("score", help="Score a PDF using the bootstrap response contract")
    score_parser.add_argument("pdf_path", type=Path, help="Path to the PDF to analyze")
    score_parser.add_argument(
        "--page-mode",
        choices=[mode.value for mode in PageModeHint],
        default=PageModeHint.AUTO.value,
        help="Optional page-mode hint for runtime policy enforcement",
    )
    score_parser.add_argument("--document-type", help="Optional document type hint for future priors")
    score_parser.add_argument("--style-similarity-min", type=float, help="Per-run override for style similarity threshold")
    score_parser.add_argument("--size-delta-pt", type=float, help="Per-run override for size delta threshold")
    score_parser.add_argument("--color-delta-e2000", type=float, help="Per-run override for color threshold")
    score_parser.add_argument("--kerning-zscore", type=float, help="Per-run override for kerning threshold")
    score_parser.add_argument("--llm-api-key", help="LLM API key (overrides LLM_API_KEY env var)")
    score_parser.add_argument("--llm-base-url", help="LLM base URL, e.g. Gemini OpenAI-compat endpoint (overrides LLM_BASE_URL)")
    score_parser.add_argument("--llm-model", help="LLM model name, e.g. gemini-2.5-pro (overrides LLM_MODEL)")
    score_parser.add_argument(
        "--format",
        choices=["json"],
        default="json",
        dest="output_format",
        help="Output format (default: json)",
    )
    score_parser.add_argument(
        "--debug-pdf",
        type=Path,
        default=None,
        dest="debug_pdf",
        help="Write annotated debug PDF with bounding boxes and font labels to this path",
    )

    # ── annotate subcommand ───────────────────────────────────────────
    annotate_parser = subparsers.add_parser(
        "annotate",
        help="Render bounding boxes and font annotations without scoring",
    )
    annotate_parser.add_argument("pdf_path", type=Path, help="Path to the PDF to annotate")
    annotate_parser.add_argument(
        "-o",
        "--output",
        type=Path,
        required=True,
        dest="output",
        help="Output path for the annotated PDF",
    )
    annotate_parser.add_argument(
        "--page-mode",
        choices=[mode.value for mode in PageModeHint],
        default=PageModeHint.AUTO.value,
        help="Optional page-mode hint for runtime policy enforcement",
    )
    annotate_parser.add_argument("--document-type", help="Optional document type hint")
    annotate_parser.add_argument("--llm-api-key", help="LLM API key (overrides LLM_API_KEY env var)")
    annotate_parser.add_argument("--llm-base-url", help="LLM base URL, e.g. Gemini OpenAI-compat endpoint (overrides LLM_BASE_URL)")
    annotate_parser.add_argument("--llm-model", help="LLM model name, e.g. gemini-2.5-pro (overrides LLM_MODEL)")

    return parser


def main() -> int:
    """Run the CLI and return a process exit code."""

    try:
        return _run()
    except KeyboardInterrupt:
        print("Interrupted by user", file=sys.stderr)
        return 130
    except BrokenPipeError:
        return EXIT_FAILURE


def _run() -> int:
    load_dotenv(ENV_FILE)
    parser = create_parser()
    args = parser.parse_args()

    if args.command == "annotate":
        return _run_annotate(args)

    if args.command != "score":
        parser.print_help(sys.stdout)
        return EXIT_SUCCESS

    if not args.pdf_path.exists() or not args.pdf_path.is_file():
        _emit_json(
            {
                "error_code": "pdf_not_found",
                "message": "The requested PDF path does not exist or is not a file.",
                "exit_code": EXIT_CONFIGURATION_ERROR,
                "source_file": str(args.pdf_path),
            },
            stream=sys.stderr,
        )
        return EXIT_CONFIGURATION_ERROR

    config = load_runtime_config(
        style_similarity_min=args.style_similarity_min,
        size_delta_pt=args.size_delta_pt,
        color_delta_e2000=args.color_delta_e2000,
        kerning_zscore=args.kerning_zscore,
        llm_api_key=args.llm_api_key,
        llm_base_url=args.llm_base_url,
        llm_model=args.llm_model,
        document_type=args.document_type,
    )
    request = DocumentRequest(
        pdf_path=args.pdf_path,
        page_mode_hint=PageModeHint(args.page_mode),
        document_type=args.document_type,
    )

    try:
        response = score_document(request, config)
    except PipelineFailure as exc:
        _emit_json(to_dict(exc.payload), stream=sys.stderr)
        return exc.payload.exit_code

    from font_analysis.debug_pdf import render_debug_pdf

    output_path = args.debug_pdf if args.debug_pdf is not None else _default_annotated_pdf_path(args.pdf_path)
    render_debug_pdf(response, args.pdf_path, output_path)
    response.annotated_output = str(output_path)
    print(f"Annotated PDF written to {output_path}", file=sys.stderr)

    _emit_json(to_dict(response), stream=sys.stdout)
    return EXIT_SUCCESS


def _run_annotate(args: argparse.Namespace) -> int:
    """Handle the ``annotate`` subcommand."""

    if not args.pdf_path.exists() or not args.pdf_path.is_file():
        _emit_json(
            {
                "error_code": "pdf_not_found",
                "message": "The requested PDF path does not exist or is not a file.",
                "exit_code": EXIT_CONFIGURATION_ERROR,
                "source_file": str(args.pdf_path),
            },
            stream=sys.stderr,
        )
        return EXIT_CONFIGURATION_ERROR

    config = load_runtime_config(
        llm_api_key=args.llm_api_key,
        llm_base_url=args.llm_base_url,
        llm_model=args.llm_model,
        document_type=args.document_type,
    )
    request = DocumentRequest(
        pdf_path=args.pdf_path,
        page_mode_hint=PageModeHint(args.page_mode),
        document_type=args.document_type,
    )

    try:
        pages, _extraction = extract_and_classify(request, config)
    except PipelineFailure as exc:
        _emit_json(to_dict(exc.payload), stream=sys.stderr)
        return exc.payload.exit_code

    from font_analysis.debug_pdf import render_annotation_pdf

    render_annotation_pdf(pages, args.pdf_path, args.output)
    print(f"Annotated PDF written to {args.output}", file=sys.stderr)
    return EXIT_SUCCESS


def _emit_json(payload: dict[str, object], *, stream: object) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True), file=stream)
