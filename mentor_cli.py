import os
import sys

from mentor.presentation.cli import run

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)


if __name__ == "__main__":
    run()
