import sys


def resolve_main_attr(name, default):
    """Return an attribute from an already-loaded ``main`` module if present.

    This preserves compatibility with tests and callers that patch attributes
    directly on ``main`` (such as API keys or service functions) without
    introducing circular imports between ``main`` and extracted modules.
    """
    main_module = sys.modules.get("main")
    if main_module is not None and hasattr(main_module, name):
        return getattr(main_module, name)
    return default
