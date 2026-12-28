"""Preserve the original python -m phase9.serve launch command."""

from .backend.serve import main, site

__all__ = ["main", "site"]

if __name__ == "__main__":
    main()
