"""Script to run the WARDEN runtime governance server."""

import sys
import os

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import start

if __name__ == "__main__":
    start()
