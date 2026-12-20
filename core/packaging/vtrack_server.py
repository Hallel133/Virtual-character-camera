"""Entry point of the frozen tracker (vtrack-server) shipped inside the app."""

import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from vtrack.cli import main

    sys.exit(main())
