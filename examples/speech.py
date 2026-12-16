"""Command line helper for the optional local speech backend."""

from kae.backends.speech import main, synthesize

__all__ = ["main", "synthesize"]

if __name__ == "__main__":
    main()
