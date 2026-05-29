"""Language Tool adapters — external service integration modules."""

__all__ = ["AdiAdapter"]


def __getattr__(name: str):  # noqa: N807
    """Lazy-import adapters so missing optional dependencies don't break package imports."""
    if name == "AdiAdapter":
        from language_tool.adapters.adi_adapter import AdiAdapter

        return AdiAdapter
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
