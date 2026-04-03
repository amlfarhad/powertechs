"""
Deterministic emerging skill bridge loaders backed by notebook, Drive, and
repo-tracked outlook artifacts.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re
from typing import Optional

import pandas as pd

from compute.artifact_lookup import find_artifact_file
from compute.skill_naming import map_keywords_to_notebook_skill, normalize_sector_name


BRIDGE_FILE_CANDIDATES = {
    "transport": ["transport_emerging_task_bridge_file.csv"],
    "energy": ["energy_emerging_task_bridge_file.csv"],
    "construction": ["const_emerging_task_bridge_file.csv"],
}

TYPESCRIPT_EXPORTS = {
    "transport": "TRANSPORT_EMERGING_TASKS",
    "energy": "ENERGY_EMERGING_TASKS",
    "construction": "CONSTRUCTION_EMERGING_TASKS",
}

TYPESCRIPT_FILE_CANDIDATES = [
    "powertechs_os/frontend/src/data/emergingTasks.ts",
    "powertechs_os/frontend/src/data/emerging_tasks.ts",
    "frontend/src/data/emergingTasks.ts",
    "frontend/src/data/emerging_tasks.ts",
]

SKILL_PREFIX_RE = re.compile(
    r"^\s*(?:emerging\s+[a-z]+\s+skill|skill)\s*:\s*",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class EmergingBridgeRow:
    soc_code: str
    task_statement: str
    domain_source: str
    raw_cluster_name: str
    canonical_skill_name: str

def _normalize_task_key(soc_code: str, task_statement: str) -> tuple[str, str]:
    normalized = re.sub(r"\s+", " ", task_statement.strip().lower())
    return soc_code.strip(), normalized


def _extract_keywords(label: str) -> list[str]:
    text = SKILL_PREFIX_RE.sub("", str(label or "")).strip()
    if not text:
        return []

    if "," in text:
        parts = [part.strip() for part in text.split(",")]
        return [part for part in parts if part][:4]

    tokens = [token.strip() for token in re.split(r"\s+", text) if token.strip()]
    if not tokens:
        return []
    return [" ".join(tokens[:4])]


def _clean_override_skill_label(label: str) -> str:
    cleaned = SKILL_PREFIX_RE.sub("", str(label or "")).strip()
    if not cleaned:
        return str(label or "").strip()
    return cleaned[:1].upper() + cleaned[1:]


def _parse_bridge_csv(path: Path) -> list[dict]:
    df = pd.read_csv(path)
    if df.empty:
        return []

    rename_map = {
        "O*NET-SOC Code": "soc_code",
        "Task": "task_statement",
        "Domain Source": "domain_source",
        "Clustered Skill New Name": "raw_cluster_name",
    }
    df = df.rename(columns=rename_map)

    required = {"soc_code", "task_statement", "domain_source", "raw_cluster_name"}
    if not required.issubset(df.columns):
        return []

    rows: list[dict] = []
    for _, row in df.iterrows():
        rows.append(
            {
                "soc_code": str(row["soc_code"]).strip(),
                "task_statement": str(row["task_statement"]).strip(),
                "domain_source": str(row["domain_source"]).strip(),
                "raw_cluster_name": str(row["raw_cluster_name"]).strip(),
            }
        )
    return rows


@lru_cache(maxsize=8)
def _load_typescript_emerging_rows(data_root: str) -> dict[str, list[dict]]:
    source_path: Optional[Path] = None

    for candidate in TYPESCRIPT_FILE_CANDIDATES:
        direct = Path(data_root) / candidate
        if direct.exists():
            source_path = direct
            break

    if source_path is None:
        for candidate in TYPESCRIPT_FILE_CANDIDATES:
            found = find_artifact_file(data_root, Path(candidate).name)
            if found:
                source_path = found
                break

    if source_path is None or not source_path.exists():
        return {}

    source = source_path.read_text()
    parsed: dict[str, list[dict]] = {}

    for sector, export_name in TYPESCRIPT_EXPORTS.items():
        match = re.search(
            rf"export const {export_name}\s*:\s*EmergingTask\[\]\s*=\s*\[(.*?)\];",
            source,
            re.S,
        )
        if not match:
            continue

        entries: list[dict] = []
        for obj_match in re.finditer(r"\{(.*?)\}", match.group(1), re.S):
            body = obj_match.group(1)

            def extract(field: str) -> str:
                field_match = re.search(
                    rf"{field}\s*:\s*(['\"])(.*?)\1",
                    body,
                    re.S,
                )
                return field_match.group(2).strip() if field_match else ""

            soc_code = extract("socCode")
            task_statement = extract("task")
            domain_source = extract("domainSource")
            clustered_skill = extract("clusteredSkill")

            if not soc_code or not task_statement or not clustered_skill:
                continue

            entries.append(
                {
                    "soc_code": soc_code,
                    "task_statement": task_statement,
                    "domain_source": domain_source or "AI/SME",
                    "raw_cluster_name": clustered_skill,
                    "canonical_skill_name": _clean_override_skill_label(
                        clustered_skill
                    ),
                }
            )

        if entries:
            parsed[sector] = entries

    return parsed


def _get_curated_override_rows(data_root: str, sector: str) -> list[dict]:
    parsed = _load_typescript_emerging_rows(data_root)
    return list(parsed.get(sector, []))


def _canonicalize_rows(data_root: str, sector: str, rows: list[dict]) -> list[EmergingBridgeRow]:
    overrides = {
        _normalize_task_key(row["soc_code"], row["task_statement"]): row[
            "canonical_skill_name"
        ]
        for row in _get_curated_override_rows(data_root, sector)
    }

    canonical_rows: list[EmergingBridgeRow] = []
    unresolved: list[str] = []

    for row in rows:
        raw_cluster_name = str(row.get("raw_cluster_name") or "").strip()
        canonical_name = None

        if raw_cluster_name:
            canonical_name = map_keywords_to_notebook_skill(
                [raw_cluster_name], sector, data_root
            )

        if not canonical_name:
            canonical_name = overrides.get(
                _normalize_task_key(row["soc_code"], row["task_statement"])
            )

        if not canonical_name:
            unresolved.append(
                f"{row['soc_code']}::{row['task_statement'][:80]}"
            )
            continue

        canonical_rows.append(
            EmergingBridgeRow(
                soc_code=row["soc_code"],
                task_statement=row["task_statement"],
                domain_source=row.get("domain_source") or "AI/SME",
                raw_cluster_name=raw_cluster_name or canonical_name,
                canonical_skill_name=canonical_name,
            )
        )

    if unresolved:
        examples = "; ".join(unresolved[:5])
        raise ValueError(
            f"Failed to resolve canonical emerging skill names for sector "
            f"{sector}: {examples}"
        )

    return canonical_rows


def _group_bridge_rows(
    sector: str,
    rows: list[EmergingBridgeRow],
    occupation_titles: dict[str, str],
) -> dict:
    grouped_rows: dict[str, list[EmergingBridgeRow]] = defaultdict(list)
    keyword_counts: dict[str, Counter[str]] = defaultdict(Counter)

    for row in rows:
        grouped_rows[row.canonical_skill_name].append(row)
        for keyword in _extract_keywords(row.raw_cluster_name):
            keyword_counts[row.canonical_skill_name][keyword] += 1

    ordered_skills = sorted(
        grouped_rows.keys(),
        key=lambda name: (-len(grouped_rows[name]), name.lower()),
    )
    cluster_ids = {skill_name: index for index, skill_name in enumerate(ordered_skills)}

    bridges: list[dict] = []
    task_id = 1
    for skill_name in ordered_skills:
        cluster_id = cluster_ids[skill_name]
        skill_rows = sorted(
            grouped_rows[skill_name],
            key=lambda row: (row.soc_code, row.task_statement.lower()),
        )
        for row in skill_rows:
            bridges.append(
                {
                    "task_id": task_id,
                    "task_statement": row.task_statement,
                    "soc_code": row.soc_code,
                    "occupation_title": occupation_titles.get(row.soc_code, ""),
                    "domain_source": row.domain_source,
                    "cluster_id": cluster_id,
                    "clustered_skill_name": skill_name,
                    "source_kind": "current",
                    "source_label": None,
                }
            )
            task_id += 1

    cluster_summary = [
        {
            "cluster_id": cluster_ids[skill_name],
            "skill_name": skill_name,
            "task_count": len(grouped_rows[skill_name]),
            "top_keywords": [
                keyword
                for keyword, _ in keyword_counts[skill_name].most_common(4)
            ],
            "source_kind": "current",
            "source_label": None,
            "current_task_count": len(grouped_rows[skill_name]),
            "etd_task_count": 0,
        }
        for skill_name in ordered_skills
    ]

    return {
        "sector": sector,
        "bridges": bridges,
        "cluster_summary": cluster_summary,
    }


def load_precomputed_task_bridge(
    data_root: str,
    sector: str,
    occupation_titles: Optional[dict[str, str]] = None,
) -> dict:
    normalized_sector = normalize_sector_name(sector)
    occupation_titles = occupation_titles or {}

    bridge_rows: list[dict] = []
    for filename in BRIDGE_FILE_CANDIDATES.get(normalized_sector, []):
        bridge_path = find_artifact_file(data_root, filename)
        if bridge_path and bridge_path.exists():
            bridge_rows = _parse_bridge_csv(bridge_path)
            if bridge_rows:
                break

    if not bridge_rows:
        bridge_rows = _get_curated_override_rows(data_root, normalized_sector)

    if not bridge_rows:
        raise ValueError(
            f"No emerging bridge artifacts found for sector {normalized_sector}"
        )

    canonical_rows = _canonicalize_rows(data_root, normalized_sector, bridge_rows)
    if not canonical_rows:
        raise ValueError(
            f"No canonical emerging bridge rows produced for sector {normalized_sector}"
        )

    bridge_payload = _group_bridge_rows(
        normalized_sector, canonical_rows, occupation_titles
    )

    invalid_labels = [
        row["clustered_skill_name"]
        for row in bridge_payload["bridges"]
        if row["clustered_skill_name"].startswith("Unmapped Skill Cluster")
    ]
    if invalid_labels:
        raise ValueError(
            f"Unresolved emerging skill labels remain for sector "
            f"{normalized_sector}: {invalid_labels[:3]}"
        )

    return bridge_payload
