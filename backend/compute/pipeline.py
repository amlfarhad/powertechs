"""
Main computation pipeline orchestrator.
Runs all analytical computations and caches results.
"""

import asyncio
from datetime import datetime
from typing import Optional
import logging
from pathlib import Path

import pandas as pd

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import AsyncSessionLocal
from db.models import (
    EmergingTask,
    Occupation,
    ComputedResult,
    ComputationRun,
    EmploymentData,
    FranceMacroDecomp,
)
from compute.clustering import (
    cluster_tasks,
    get_cluster_keywords,
    map_clusters_to_skills,
)
from compute.accepted_skills import (
    build_emerging_skill_summary,
    load_accepted_skills_for_sector,
    merge_task_bridge_with_accepted_skills,
)
from compute.artifact_lookup import find_artifact_file
from compute.lq_forecaster import compute_lq_growth, compute_skill_aggregates
from compute.policy_overlay import compute_policy_overlay
from compute.dci import compute_dci
from compute.task_bridge import build_task_bridges
from compute.emerging_bridge_assets import load_precomputed_task_bridge
from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

SECTORS = ["transport", "energy", "construction"]


def _normalize_sector_name(value: str) -> str:
    text = (value or "").strip().lower()
    if text in {"transport", "transportation"}:
        return "transport"
    if text == "construction":
        return "construction"
    if text == "energy":
        return "energy"
    return text


def _display_sector_name(value: str) -> str:
    if value == "transport":
        return "transportation"
    return value


def _load_precomputed_skill_growth(data_root: Path) -> dict[str, list[dict]]:
    files = {
        "energy": "projected_skill_growth_CA_LQ_k20_ENERGY_FUZZY.csv",
        "construction": "projected_skill_growth_CA_LQ_k75_CONSTRUCTION_FUZZY.csv",
        "transport": "projected_skill_growth_CA_LQ_k20_TRANSPORTATION_FUZZY.csv",
    }

    result: dict[str, list[dict]] = {}
    for sector, filename in files.items():
        path = find_artifact_file(str(data_root), filename)
        if not path or not path.exists():
            continue

        df = pd.read_csv(path)
        if (
            "Analyzed Skill Name" not in df.columns
            or "Weighted Average Growth Pct" not in df.columns
        ):
            continue

        rows: list[dict] = []
        display_sector = _display_sector_name(sector)
        for _, row in df.iterrows():
            growth = float(row["Weighted Average Growth Pct"]) * 100.0
            direction = "growth" if growth > 0 else "decline" if growth < 0 else "flat"
            rows.append(
                {
                    "skill_name": str(row["Analyzed Skill Name"]),
                    "ca_scaled_growth_pct": growth,
                    "lq": None,
                    "direction": direction,
                    "sector": display_sector,
                }
            )
        rows.sort(key=lambda x: x["ca_scaled_growth_pct"], reverse=True)
        result[sector] = rows

    return result


def _load_precomputed_policy_overlay(data_root: Path) -> dict[str, dict]:
    combined_file = find_artifact_file(
        str(data_root), "policy_caveat_overlay_all_sectors.csv"
    )
    if not combined_file or not combined_file.exists():
        return {}

    df = pd.read_csv(combined_file)
    needed = {
        "Sector",
        "Analyzed Skill Name",
        "Weighted Average Growth Pct",
        "CA_Direction",
        "FR_ContributionPct",
        "FR_Direction",
        "CaveatFlag",
        "MappedMacro_Skill",
    }
    if not needed.issubset(df.columns):
        return {}

    out: dict[str, dict] = {}
    for sector in SECTORS:
        sector_df = df[df["Sector"].astype(str).map(_normalize_sector_name) == sector]
        skills: list[dict] = []
        summary: dict[str, int] = {}

        display_sector = _display_sector_name(sector)
        for _, row in sector_df.iterrows():
            caveat_flag = str(row["CaveatFlag"])
            summary[caveat_flag] = summary.get(caveat_flag, 0) + 1
            skills.append(
                {
                    "skill_name": str(row["Analyzed Skill Name"]),
                    "ca_growth_pct": float(row["Weighted Average Growth Pct"]) * 100.0,
                    "ca_direction": str(row["CA_Direction"]).lower(),
                    "fr_contribution_pct": None
                    if pd.isna(row["FR_ContributionPct"])
                    else float(row["FR_ContributionPct"]),
                    "fr_direction": None
                    if pd.isna(row["FR_Direction"])
                    else str(row["FR_Direction"]).lower(),
                    "caveat_flag": caveat_flag,
                    "macro_skill": None
                    if pd.isna(row["MappedMacro_Skill"])
                    else str(row["MappedMacro_Skill"]),
                    "sector": display_sector,
                }
            )

        out[sector] = {"skills": skills, "summary": summary}

    return out


async def update_run_status(
    db: AsyncSession,
    run_id: int,
    status: str,
    progress: Optional[int] = None,
    current_step: Optional[str] = None,
    error_message: Optional[str] = None,
):
    """Update computation run status."""
    values = {"status": status}
    if progress is not None:
        values["progress"] = progress
    if current_step is not None:
        values["current_step"] = current_step
    if error_message is not None:
        values["error_message"] = error_message
    if status == "running" and "started_at" not in values:
        values["started_at"] = datetime.utcnow()
    if status in ("completed", "failed"):
        values["completed_at"] = datetime.utcnow()

    await db.execute(
        update(ComputationRun).where(ComputationRun.id == run_id).values(**values)
    )
    await db.commit()


async def cache_result(
    db: AsyncSession,
    result_type: str,
    data: dict,
    sector: Optional[str] = None,
    run_id: Optional[int] = None,
):
    """Cache a computation result."""
    # Check if result exists
    query = select(ComputedResult).where(ComputedResult.result_type == result_type)
    if sector:
        query = query.where(ComputedResult.sector == sector)
    else:
        query = query.where(ComputedResult.sector.is_(None))

    result = await db.execute(query)
    existing = result.scalar_one_or_none()

    if existing:
        existing.data = data
        existing.computed_at = datetime.utcnow()
        existing.is_valid = True
        existing.computation_run_id = run_id
    else:
        new_result = ComputedResult(
            result_type=result_type,
            sector=sector,
            data=data,
            is_valid=True,
            computation_run_id=run_id,
        )
        db.add(new_result)

    await db.commit()


async def run_full_pipeline(run_id: int):
    """
    Full recomputation pipeline triggered when tasks change.

    Pipeline steps:
    1. Fetch all current tasks
    2. Cluster tasks into skills (TF-IDF + KMeans)
    3. Map clusters to skill names
    4. Update task records with cluster assignments
    5. Compute LQ-scaled growth projections
    6. Apply policy caveat overlay (CA vs France)
    7. Calculate Direction Consistency Index
    8. Build task bridges per sector
    9. Cache all results
    """
    async with AsyncSessionLocal() as db:
        try:
            logger.info(f"Starting computation pipeline (run_id={run_id})")
            await update_run_status(
                db, run_id, "running", progress=0, current_step="Initializing"
            )

            # =================================================================
            # Step 1: Fetch all tasks
            # =================================================================
            await update_run_status(
                db, run_id, "running", progress=5, current_step="Fetching tasks"
            )

            result = await db.execute(
                select(EmergingTask, Occupation)
                .outerjoin(Occupation, EmergingTask.occupation_id == Occupation.id)
                .where(EmergingTask.validated == True)
            )
            rows = result.all()

            if not rows:
                logger.warning("No validated tasks found, skipping computation")
                await update_run_status(
                    db,
                    run_id,
                    "completed",
                    progress=100,
                    current_step="No tasks to process",
                )
                return

            tasks_data = [
                {
                    "id": task.id,
                    "task_statement": task.task_statement,
                    "domain_source": task.domain_source,
                    "soc_code": occ.soc_code if occ else "",
                    "occupation_title": occ.title if occ else "",
                    "sector": task.sector or (occ.sector if occ else None),
                    "time_horizon": task.time_horizon,
                    "importance_score": task.importance_score or 3.0,
                    "accepted_skill_id": task.accepted_skill_id,
                }
                for task, occ in rows
            ]

            task_count = len(tasks_data)
            logger.info(f"Fetched {task_count} validated tasks")

            # =================================================================
            # Step 2: Cluster tasks (TF-IDF + KMeans)
            # =================================================================
            await update_run_status(
                db, run_id, "running", progress=15, current_step="Clustering tasks"
            )

            sector_cluster_keywords: dict[str, dict[int, list[str]]] = {}
            sector_skill_names: dict[str, dict[int, str]] = {}

            # =================================================================
            # Step 3: Map clusters to skill names
            # =================================================================
            await update_run_status(
                db, run_id, "running", progress=25, current_step="Mapping skills"
            )

            for sector in SECTORS:
                sector_tasks = [
                    t
                    for t in tasks_data
                    if t["sector"] == sector and not t["accepted_skill_id"]
                ]
                if not sector_tasks:
                    continue

                task_statements = [t["task_statement"] for t in sector_tasks]
                cluster_labels, vectorizer, kmeans = cluster_tasks(
                    task_statements, k=settings.clustering_k
                )
                cluster_keywords = get_cluster_keywords(vectorizer, kmeans, top_n=6)
                skill_names = map_clusters_to_skills(
                    cluster_keywords,
                    sector=sector,
                    notebook_data_root=settings.precomputed_data_root,
                    allow_fallback=False,
                )

                sector_cluster_keywords[sector] = cluster_keywords
                sector_skill_names[sector] = skill_names

                for i, task in enumerate(sector_tasks):
                    label = int(cluster_labels[i])
                    task["cluster_id"] = label
                    task["clustered_skill_name"] = skill_names.get(
                        label, f"Skill Cluster {label}"
                    )

            # =================================================================
            # Step 4: Update task records with cluster assignments
            # =================================================================
            await update_run_status(
                db, run_id, "running", progress=35, current_step="Updating task records"
            )

            for task in tasks_data:
                if task["accepted_skill_id"]:
                    continue
                await db.execute(
                    update(EmergingTask)
                    .where(EmergingTask.id == task["id"])
                    .values(
                        cluster_id=task["cluster_id"],
                        clustered_skill_name=task["clustered_skill_name"],
                    )
                )
            await db.commit()

            # =================================================================
            # Step 5: Compute LQ-scaled growth projections
            # =================================================================
            await update_run_status(
                db, run_id, "running", progress=45, current_step="Computing LQ growth"
            )

            if settings.use_precomputed_notebook_outputs:
                data_root = Path(settings.precomputed_data_root)
                precomputed_growth = _load_precomputed_skill_growth(data_root)
                precomputed_policy = _load_precomputed_policy_overlay(data_root)

                if precomputed_growth:
                    skill_growth_results = {}
                    for sector in SECTORS:
                        sector_tasks = [t for t in tasks_data if t["sector"] == sector]
                        skills = precomputed_growth.get(sector, [])
                        if not skills:
                            continue

                        skill_growth_results[sector] = {
                            "skills": skills,
                            "task_count": len(skills),
                        }
                        await cache_result(
                            db,
                            "skill_growth",
                            skill_growth_results[sector],
                            sector,
                            run_id,
                        )

                    all_skills = []
                    for sector, result in skill_growth_results.items():
                        display_sector = _display_sector_name(sector)
                        for skill in result["skills"]:
                            all_skills.append({**skill, "sector": display_sector})

                    total_skill_count = sum(
                        len(result["skills"])
                        for result in skill_growth_results.values()
                    )

                    await cache_result(
                        db,
                        "skill_growth",
                        {"skills": all_skills, "task_count": total_skill_count},
                        None,
                        run_id,
                    )

                    await update_run_status(
                        db,
                        run_id,
                        "running",
                        progress=60,
                        current_step="Computing policy overlay",
                    )

                    policy_results = {}
                    for sector in SECTORS:
                        overlay = precomputed_policy.get(sector)
                        if not overlay:
                            continue
                        policy_results[sector] = overlay
                        await cache_result(db, "policy_caveat", overlay, sector, run_id)

                    all_policy = []
                    summary = {}
                    for sector, result in policy_results.items():
                        display_sector = _display_sector_name(sector)
                        for skill in result.get("skills", []):
                            all_policy.append({**skill, "sector": display_sector})
                        for flag, count in result.get("summary", {}).items():
                            summary[flag] = summary.get(flag, 0) + count

                    await cache_result(
                        db,
                        "policy_caveat",
                        {"skills": all_policy, "summary": summary},
                        None,
                        run_id,
                    )

                    await update_run_status(
                        db, run_id, "running", progress=75, current_step="Computing DCI"
                    )
                    dci_results = compute_dci(policy_results)
                    await cache_result(
                        db, "dci", {"sectors": dci_results}, None, run_id
                    )

                    await update_run_status(
                        db,
                        run_id,
                        "running",
                        progress=85,
                        current_step="Building task bridges",
                    )

                    occupation_titles = {
                        task["soc_code"]: task.get("occupation_title", "")
                        for task in tasks_data
                        if task.get("soc_code")
                    }

                    merged_bridges: dict[str, dict] = {}
                    for sector in SECTORS:
                        bridge = load_precomputed_task_bridge(
                            str(data_root),
                            sector,
                            occupation_titles=occupation_titles,
                        )
                        accepted_skills = await load_accepted_skills_for_sector(
                            db, sector
                        )
                        bridge = merge_task_bridge_with_accepted_skills(
                            sector=sector,
                            base_bridge=bridge,
                            accepted_skills=accepted_skills,
                        )
                        merged_bridges[sector] = bridge
                        await cache_result(
                            db, "task_bridge", bridge, sector, run_id
                        )

                    await cache_result(
                        db,
                        "emerging_skill_summary",
                        build_emerging_skill_summary(merged_bridges),
                        None,
                        run_id,
                    )

                    await update_run_status(
                        db,
                        run_id,
                        "running",
                        progress=95,
                        current_step="Caching macro decomp",
                    )

                    france_result = await db.execute(select(FranceMacroDecomp))
                    france_rows = france_result.scalars().all()
                    france_data = {}
                    for row in france_rows:
                        if row.sector not in france_data:
                            france_data[row.sector] = []
                        france_data[row.sector].append(
                            {
                                "subsector": row.subsector,
                                "scale_effect": row.scale_effect,
                                "mix_effect": row.mix_effect,
                                "total_change": row.total_change,
                                "contribution_pct": row.contribution_pct,
                            }
                        )

                    for sector, rows in france_data.items():
                        total_positive = sum(
                            r["total_change"]
                            for r in rows
                            if (r.get("total_change") or 0) > 0
                        )
                        total_negative = abs(
                            sum(
                                r["total_change"]
                                for r in rows
                                if (r.get("total_change") or 0) < 0
                            )
                        )
                        total_signal = total_positive + total_negative

                        signal_balance = None
                        if total_signal > 0:
                            signal_balance = (
                                (total_positive - total_negative) / total_signal
                            ) * 100

                        await cache_result(
                            db,
                            "macro_decomp",
                            {"rows": rows, "signal_balance_pct": signal_balance},
                            sector,
                            run_id,
                        )

                    await update_run_status(
                        db, run_id, "completed", progress=100, current_step="Completed"
                    )
                    logger.info(
                        f"Computation pipeline completed using precomputed notebook outputs (run_id={run_id})"
                    )
                    return

            # Fetch employment data
            emp_result = await db.execute(
                select(EmploymentData, Occupation).join(
                    Occupation, EmploymentData.occupation_id == Occupation.id
                )
            )
            emp_rows = emp_result.all()

            employment_data = {}
            for emp, occ in emp_rows:
                employment_data[occ.soc_code] = {
                    "ca_employment": emp.ca_employment or 0,
                    "national_employment": emp.national_employment or 0,
                    "projected_openings": emp.projected_openings or 0,
                    "lq": emp.lq,
                }

            # Compute skill growth for each sector
            skill_growth_results = {}
            for sector in SECTORS:
                sector_tasks = [
                    t
                    for t in tasks_data
                    if t["sector"] == sector and not t["accepted_skill_id"]
                ]
                if sector_tasks:
                    growth = compute_skill_aggregates(sector_tasks, employment_data)
                    skill_growth_results[sector] = {
                        "skills": growth,
                        "task_count": len(sector_tasks),
                    }
                    await cache_result(
                        db, "skill_growth", skill_growth_results[sector], sector, run_id
                    )

            # Also cache combined results
            all_skills = []
            for sector, result in skill_growth_results.items():
                for skill in result["skills"]:
                    skill["sector"] = sector
                    all_skills.append(skill)

            await cache_result(
                db,
                "skill_growth",
                {
                    "skills": all_skills,
                    "task_count": len(
                        [task for task in tasks_data if not task["accepted_skill_id"]]
                    ),
                },
                None,
                run_id,
            )

            # =================================================================
            # Step 6: Policy caveat overlay (CA vs France)
            # =================================================================
            await update_run_status(
                db,
                run_id,
                "running",
                progress=60,
                current_step="Computing policy overlay",
            )

            # Fetch France macro decomposition data
            france_result = await db.execute(select(FranceMacroDecomp))
            france_rows = france_result.scalars().all()

            france_data = {}
            for row in france_rows:
                if row.sector not in france_data:
                    france_data[row.sector] = []
                france_data[row.sector].append(
                    {
                        "subsector": row.subsector,
                        "scale_effect": row.scale_effect,
                        "mix_effect": row.mix_effect,
                        "total_change": row.total_change,
                        "contribution_pct": row.contribution_pct,
                    }
                )

            policy_results = {}
            for sector in SECTORS:
                if sector in skill_growth_results and sector in france_data:
                    overlay = compute_policy_overlay(
                        skill_growth_results[sector]["skills"], france_data[sector]
                    )
                    policy_results[sector] = overlay
                    await cache_result(db, "policy_caveat", overlay, sector, run_id)

            # Combined policy results
            all_policy = []
            summary = {}
            for sector, result in policy_results.items():
                for skill in result.get("skills", []):
                    skill["sector"] = sector
                    all_policy.append(skill)
                    flag = skill.get("caveat_flag", "Unknown")
                    summary[flag] = summary.get(flag, 0) + 1

            await cache_result(
                db,
                "policy_caveat",
                {"skills": all_policy, "summary": summary},
                None,
                run_id,
            )

            # =================================================================
            # Step 7: Direction Consistency Index
            # =================================================================
            await update_run_status(
                db, run_id, "running", progress=75, current_step="Computing DCI"
            )

            dci_results = compute_dci(policy_results)
            await cache_result(db, "dci", {"sectors": dci_results}, None, run_id)

            # =================================================================
            # Step 8: Build task bridges per sector
            # =================================================================
            await update_run_status(
                db, run_id, "running", progress=85, current_step="Building task bridges"
            )

            merged_bridges: dict[str, dict] = {}
            for sector in SECTORS:
                sector_tasks = [
                    t
                    for t in tasks_data
                    if t["sector"] == sector and not t["accepted_skill_id"]
                ]
                accepted_skills = await load_accepted_skills_for_sector(db, sector)
                if not sector_tasks and not accepted_skills:
                    continue

                base_bridge = (
                    build_task_bridges(
                        sector_tasks,
                        sector_cluster_keywords.get(sector, {}),
                        sector_skill_names.get(sector, {}),
                    )
                    if sector_tasks
                    else {"sector": sector, "bridges": [], "cluster_summary": []}
                )
                bridge = merge_task_bridge_with_accepted_skills(
                    sector=sector,
                    base_bridge=base_bridge,
                    accepted_skills=accepted_skills,
                )
                merged_bridges[sector] = bridge
                await cache_result(db, "task_bridge", bridge, sector, run_id)

            await cache_result(
                db,
                "emerging_skill_summary",
                build_emerging_skill_summary(merged_bridges),
                None,
                run_id,
            )

            # =================================================================
            # Step 9: Cache macro decomposition (from France data)
            # =================================================================
            await update_run_status(
                db, run_id, "running", progress=95, current_step="Caching macro decomp"
            )

            for sector, rows in france_data.items():
                # Compute signal balance
                total_positive = sum(
                    r["total_change"] for r in rows if (r.get("total_change") or 0) > 0
                )
                total_negative = abs(
                    sum(
                        r["total_change"]
                        for r in rows
                        if (r.get("total_change") or 0) < 0
                    )
                )
                total_signal = total_positive + total_negative

                signal_balance = None
                if total_signal > 0:
                    signal_balance = (
                        (total_positive - total_negative) / total_signal
                    ) * 100

                await cache_result(
                    db,
                    "macro_decomp",
                    {"rows": rows, "signal_balance_pct": signal_balance},
                    sector,
                    run_id,
                )

            # =================================================================
            # Complete
            # =================================================================
            await update_run_status(
                db, run_id, "completed", progress=100, current_step="Completed"
            )
            logger.info(f"Computation pipeline completed (run_id={run_id})")

        except Exception as e:
            logger.error(f"Computation pipeline failed: {e}", exc_info=True)
            await update_run_status(
                db, run_id, "failed", current_step="Failed", error_message=str(e)
            )
            raise
