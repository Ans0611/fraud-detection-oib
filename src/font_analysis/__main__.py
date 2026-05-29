"""Module entry point for python -m font_analysis."""

from __future__ import annotations

import sys

from font_analysis.cli import main


if __name__ == "__main__":
    sys.exit(main())
