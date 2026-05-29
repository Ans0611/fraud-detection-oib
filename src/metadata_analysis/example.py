"""Usage example for the metadata analysis module."""

import json

from metadata_analysis import analyze_pdf_metadata


def main():
    pdf_paths = [
        "Final images/metadata/Metadata suspicious origin.pdf",
        "Final images/metadata/Metadata_document edited.pdf",
        "Final images/metadata/Payslip 2_font mismatch_spelling mistake_Edited.pdf",
    ]

    for path in pdf_paths:
        print(f"\n{'=' * 60}")
        print(f"Analyzing: {path}")
        print("=" * 60)
        result = analyze_pdf_metadata(path)
        print(json.dumps(result.model_dump(), indent=2))


if __name__ == "__main__":
    main()
