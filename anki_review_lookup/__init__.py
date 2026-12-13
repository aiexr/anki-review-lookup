"""Anki entry point; core remains importable by stdlib-only unit tests."""

try:
    from aqt import mw
except ModuleNotFoundError as exc:
    if exc.name != "aqt":
        raise
else:
    if mw is not None:
        from .integration import ReviewLookup
        _controller = ReviewLookup()
