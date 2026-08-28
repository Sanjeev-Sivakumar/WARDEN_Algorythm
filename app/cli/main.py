"""WARDEN CLI entry point module."""

import sys
from app.cli.commands import app


def main() -> None:
    """Main CLI entry function."""
    app()


if __name__ == "__main__":
    main()
