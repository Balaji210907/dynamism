"""Locate the repository's data files (catalog, models) at runtime."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def repo_root() -> Path:
    override = os.environ.get("DYNAMISM_REPO_ROOT")
    if override:
        return Path(override).resolve()
    here = Path(__file__).resolve()
    for parent in [here, *here.parents]:
        if (parent / "catalog").is_dir() and (parent / "models").is_dir():
            return parent
    # apps/api/dynamism -> repository root
    return here.parents[3]


def catalog_dir() -> Path:
    return repo_root() / "catalog"


def models_dir() -> Path:
    return repo_root() / "models"


def agents_dir() -> Path:
    return repo_root() / "agents"


def skills_dir() -> Path:
    return repo_root() / "skills"
