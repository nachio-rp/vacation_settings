"""Schema library compatibility.

Home Assistant 2026.11 validates input with ``probatio``. Older versions use
``voluptuous``. Both offer the same ``Schema``, ``Required`` and ``Optional``
that this integration needs, so we import whichever is available.
"""

from __future__ import annotations

try:
    import probatio as vol
except ImportError:  # pragma: no cover - older Home Assistant versions
    import voluptuous as vol  # type: ignore[no-redef]

__all__ = ["vol"]
