"""
Helpers for canonicalizing, loading, and merging accepted ETD skills.
"""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from typing import Any, Optional

from openai import AsyncOpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from compute.skill_naming import (
    clean_display_skill_label,
    looks_like_task_label,
    map_keywords_to_notebook_skill,
    normalize_sector_name,
    normalize_skill_name,
)
from config import get_settings
from db.models import AcceptedEmergingSkill, EmergingTask

settings = get_settings()


CANONICALIZE_ETD_SKILL_PROMPT = """You are converting an ETD-generated output into the professional skill naming style used across a workforce intelligence platform.

Sector: {sector}
Current label: {label}
Top keywords: {keywords}
Supporting tasks:
{tasks}

Return one concise professional skill name that:
1. Is a noun phrase, not a task sentence.
2. Uses title case.
3. Sounds like a website-ready analyzed skill label.
4. Stays under 6 words when possible.
5. Does not include commas or the prefix "Emerging Skill".

Return only the skill name.
"""


def compute_task_fingerprint(task: Any) -> str:
    if hasattr(task, "model_dump"):
        payload = task.model_dump(mode="json", exclude_none=True)
    else:
        payload = {
            key: value
            for key, value in dict(task).items()
            if value is not None
        }
    stable_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha1(stable_json.encode("utf-8")).hexdigest()[:16]


def merge_keyword_lists(*keyword_lists: list[str], limit: int = 4) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for keyword_list in keyword_lists:
        for keyword in keyword_list or []:
            normalized = str(keyword).strip().lower()
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            merged.append(str(keyword).strip())
            if len(merged) >= limit:
                return merged
    return merged


async def canonicalize_etd_skill_name(
    *,
    sector: str,
    proposed_label: str,
    raw_label: Optional[str],
    top_keywords: list[str],
    evidence_tasks: list[str],
    client: Optional[AsyncOpenAI] = None,
) -> str:
    normalized_sector = normalize_sector_name(sector)
    raw_candidate = raw_label or proposed_label or ""
    notebook_match = map_keywords_to_notebook_skill(
        [raw_candidate, proposed_label, *top_keywords],
        normalized_sector,
        settings.precomputed_data_root,
    )
    if notebook_match:
        return notebook_match

    cleaned = clean_display_skill_label(proposed_label or raw_candidate)
    if cleaned and not looks_like_task_label(cleaned):
        return cleaned

    if client is None and settings.openai_api_key:
        client = AsyncOpenAI(api_key=settings.openai_api_key)

    if client is not None:
        prompt = CANONICALIZE_ETD_SKILL_PROMPT.format(
            sector=normalized_sector.title(),
            label=raw_candidate or proposed_label or ", ".join(top_keywords[:3]) or "Untitled Skill",
            keywords=", ".join(top_keywords[:6]) or "None",
            tasks="\n".join(f"- {task}" for task in evidence_tasks[:4]) or "- None",
        )
        response = await client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {
                    "role": "system",
                    "content": "You are a workforce intelligence analyst. Return only the rewritten skill name.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=40,
        )
        llm_name = clean_display_skill_label(
            response.choices[0].message.content.strip().strip('"')
        )
        notebook_match = map_keywords_to_notebook_skill(
            [llm_name, *top_keywords],
            normalized_sector,
            settings.precomputed_data_root,
        )
        if notebook_match:
            return notebook_match
        if llm_name:
            return llm_name

    keyword_match = map_keywords_to_notebook_skill(
        top_keywords,
        normalized_sector,
        settings.precomputed_data_root,
    )
    if keyword_match:
        return keyword_match

    if cleaned:
        return cleaned

    fallback = clean_display_skill_label(" and ".join(top_keywords[:2]))
    return fallback or "Emerging Skill"


async def load_accepted_skills_for_sector(
    db: AsyncSession, sector: str
) -> list[AcceptedEmergingSkill]:
    normalized_sector = normalize_sector_name(sector)
    result = await db.execute(
        select(AcceptedEmergingSkill)
        .where(AcceptedEmergingSkill.sector == normalized_sector)
        .options(
            selectinload(AcceptedEmergingSkill.tasks).selectinload(
                EmergingTask.occupation
            )
        )
        .order_by(AcceptedEmergingSkill.accepted_at.asc(), AcceptedEmergingSkill.id.asc())
    )
    return result.scalars().unique().all()


def merge_task_bridge_with_accepted_skills(
    *,
    sector: str,
    base_bridge: Optional[dict],
    accepted_skills: list[AcceptedEmergingSkill],
) -> dict:
    cluster_lookup: OrderedDict[str, dict] = OrderedDict()
    normalized_sector = normalize_sector_name(sector)
    base_bridge = base_bridge or {"sector": normalized_sector, "bridges": [], "cluster_summary": []}

    base_tasks_by_cluster: dict[int, list[dict]] = {}
    for bridge in base_bridge.get("bridges", []):
        base_tasks_by_cluster.setdefault(int(bridge["cluster_id"]), []).append(bridge)

    for cluster in base_bridge.get("cluster_summary", []):
        key = normalize_skill_name(cluster["skill_name"])
        cluster_lookup[key] = {
            "skill_name": cluster["skill_name"],
            "current_tasks": list(base_tasks_by_cluster.get(int(cluster["cluster_id"]), [])),
            "etd_tasks": [],
            "top_keywords": list(cluster.get("top_keywords") or []),
        }

    for accepted_skill in accepted_skills:
        key = normalize_skill_name(accepted_skill.canonical_skill_name)
        if key not in cluster_lookup:
            cluster_lookup[key] = {
                "skill_name": accepted_skill.canonical_skill_name,
                "current_tasks": [],
                "etd_tasks": [],
                "top_keywords": list(accepted_skill.top_keywords or []),
            }
        else:
            cluster_lookup[key]["top_keywords"] = merge_keyword_lists(
                cluster_lookup[key]["top_keywords"],
                list(accepted_skill.top_keywords or []),
                limit=4,
            )

        for task in sorted(
            accepted_skill.tasks,
            key=lambda item: (
                item.created_at.isoformat() if item.created_at else "",
                item.id,
            ),
        ):
            cluster_lookup[key]["etd_tasks"].append(
                {
                    "task_id": task.id,
                    "task_statement": task.task_statement,
                    "soc_code": task.occupation.soc_code if task.occupation else "",
                    "occupation_title": task.occupation.title if task.occupation else "",
                    "domain_source": task.domain_source,
                    "clustered_skill_name": accepted_skill.canonical_skill_name,
                    "source_kind": "etd",
                    "source_label": "ETD",
                }
            )

    ordered_entries = sorted(
        cluster_lookup.values(),
        key=lambda item: (
            -(len(item["current_tasks"]) + len(item["etd_tasks"])),
            item["skill_name"].lower(),
        ),
    )

    merged_bridges: list[dict] = []
    merged_summary: list[dict] = []
    task_id = 1

    for cluster_id, entry in enumerate(ordered_entries):
        current_tasks = list(entry["current_tasks"])
        etd_tasks = list(entry["etd_tasks"])
        total_tasks = len(current_tasks) + len(etd_tasks)
        current_task_count = len(current_tasks)
        etd_task_count = len(etd_tasks)

        if current_task_count and etd_task_count:
            source_kind = "hybrid"
            source_label = "Expanded"
        elif etd_task_count:
            source_kind = "etd"
            source_label = "New"
        else:
            source_kind = "current"
            source_label = None

        ordered_tasks = [
            *[
                {
                    **task,
                    "source_kind": "current",
                    "source_label": None,
                }
                for task in current_tasks
            ],
            *etd_tasks,
        ]

        for task in ordered_tasks:
            merged_bridges.append(
                {
                    "task_id": task_id,
                    "task_statement": task["task_statement"],
                    "soc_code": task["soc_code"],
                    "occupation_title": task.get("occupation_title", ""),
                    "domain_source": task.get("domain_source", ""),
                    "cluster_id": cluster_id,
                    "clustered_skill_name": entry["skill_name"],
                    "source_kind": task.get("source_kind", "current"),
                    "source_label": task.get("source_label"),
                }
            )
            task_id += 1

        merged_summary.append(
            {
                "cluster_id": cluster_id,
                "skill_name": entry["skill_name"],
                "task_count": total_tasks,
                "top_keywords": merge_keyword_lists(entry["top_keywords"], limit=4),
                "source_kind": source_kind,
                "source_label": source_label,
                "current_task_count": current_task_count,
                "etd_task_count": etd_task_count,
            }
        )

    return {
        "sector": normalized_sector,
        "bridges": merged_bridges,
        "cluster_summary": merged_summary,
    }


def build_emerging_skill_summary(bridges_by_sector: dict[str, dict]) -> dict:
    sector_counts: dict[str, int] = {}
    skills: list[dict] = []

    for sector, payload in bridges_by_sector.items():
        clusters = payload.get("cluster_summary", [])
        sector_counts[sector] = len(clusters)
        for cluster in clusters:
            skills.append(
                {
                    "sector": sector,
                    "skill_name": cluster["skill_name"],
                    "task_count": cluster["task_count"],
                    "top_keywords": list(cluster.get("top_keywords") or []),
                    "source_kind": cluster.get("source_kind", "current"),
                    "source_label": cluster.get("source_label"),
                    "current_task_count": cluster.get("current_task_count", 0),
                    "etd_task_count": cluster.get("etd_task_count", 0),
                }
            )

    return {
        "skills": skills,
        "total_skills": len(skills),
        "sector_counts": sector_counts,
    }
