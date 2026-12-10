"""Shared core for Veyon DualCursor.

Import `core.native` to check whether the optional Rust extension is active.
"""

from core.native import HAS_RUST, backend_name  # noqa: F401

__all__ = ["HAS_RUST", "backend_name"]
