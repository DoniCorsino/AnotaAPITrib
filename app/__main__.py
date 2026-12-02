"""python -m app: a entrada de linha de comando está em controllers/cli.py."""

import sys

from app.controllers.cli import main

if __name__ == "__main__":
    sys.exit(main())
