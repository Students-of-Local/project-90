#!/usr/bin/env python3
"""Deterministic verification checker for toolkit 'format-parse' (delegates to family checkers)."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from toolkits._base import toolkit_check_cli  # noqa: E402

if __name__ == "__main__":
    sys.exit(toolkit_check_cli("format-parse"))
