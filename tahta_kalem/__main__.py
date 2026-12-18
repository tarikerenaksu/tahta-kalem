"""Entry point for `python -m tahta_kalem` and `tahta-kalem` CLI."""

import sys
from .app import main

if __name__ == "__main__":
    sys.exit(main())
