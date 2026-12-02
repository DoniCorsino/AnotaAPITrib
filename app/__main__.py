"""python -m app: a entrada de linha de comando está em api/cli.py."""

from __future__ import annotations

import sys

from app.api.cli import main

if __name__ == "__main__":
    sys.exit(main())
