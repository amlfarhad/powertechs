"""
Shared artifact discovery for notebook, Drive, and repo-mounted data files.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional


def artifact_search_roots(data_root: str) -> list[Path]:
    roots: list[Path] = []

    candidates = [
        Path(data_root),
        Path("/powertechs_data"),
        Path("/import_data"),
        Path("/v1_data/powertechs_os"),
        Path("/v1_data/emerging_tasks_db"),
        Path.home() / "Downloads",
    ]

    seen: set[str] = set()
    for candidate in candidates:
        if not candidate.exists():
            continue
        key = str(candidate.resolve()) if candidate.exists() else str(candidate)
        if key in seen:
            continue
        seen.add(key)
        roots.append(candidate)

    return roots


@lru_cache(maxsize=128)
def find_artifact_file(data_root: str, filename: str) -> Optional[Path]:
    for root in artifact_search_roots(data_root):
        direct = root / filename
        if direct.exists():
            return direct

        matches = sorted(root.rglob(filename))
        if matches:
            return matches[0]

    return None
