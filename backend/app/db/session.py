"""Legacy session helper for routers that import `app.db.session`.
Provides the FastAPI dependency `get_db` used by older modules.
"""

from app.core.database import get_db
