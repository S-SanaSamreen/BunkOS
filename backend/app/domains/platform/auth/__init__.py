"""Compatibility shim for legacy imports.
Provides the symbols `get_current_user` and `require_permission` expected by legacy routers.
These are re‑exported from the newer auth modules.
"""

# Re‑export `require_permission` and provide a compatible `get_current_user`.
# The original code expects `get_current_user` to return the authenticated user context.
# We alias it to the existing `get_authenticated_session` which provides the same data.
from app.core.dependencies import get_authenticated_session as get_current_user, require_permission  # noqa: F401
