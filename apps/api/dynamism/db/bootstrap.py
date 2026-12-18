"""Database bootstrap: apply migrations and seed the local profile."""

from __future__ import annotations

from ..config import Settings
from .migrate import upgrade_database
from .session import seed_local_profile


def ensure_database(settings: Settings) -> None:
    """Bring the database to head. Idempotent, safe to run at every start."""
    upgrade_database(settings.effective_database_url)
    seed_local_profile()
