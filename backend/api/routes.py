"""
API routes for Dynamic PowerTechsOS.
All endpoints under /api/v1/
"""

from datetime import datetime
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from sqlalchemy import select, func, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.database import get_db
from db.models import (
    AcceptedEmergingSkill,
    EmergingTask,
    Occupation,
    Industry,
    TechnologyTrend,
    Certification,
    WorkforceTransition,
    ComputedResult,
    ComputationRun,
    EmploymentData,
    FranceMacroDecomp,
)
from api.schemas import (
    TaskCreate,
    TaskResponse,
    TaskBatchCreate,
    TaskListResponse,
    TaskPushResponse,
    OccupationResponse,
    IndustryResponse,
    TrendResponse,
    CertificationResponse,
    TransitionResponse,
    SkillGrowthResponse,
    PolicyCaveatResponse,
    MacroDecompResponse,
    DCIResponse,
    TaskBridgeResponse,
    EmergingSkillSummaryResponse,
    ComputationStatusResponse,
    ETDGenerateRequest,
    ETDGenerateResponse,
    ETDValidateRequest,
    ETDValidateResponse,
    ETDAcceptRequest,
    ETDAcceptResponse,
)
from compute.accepted_skills import (
    build_emerging_skill_summary,
    canonicalize_etd_skill_name,
    load_accepted_skills_for_sector,
    merge_keyword_lists,
    merge_task_bridge_with_accepted_skills,
)
from compute.industry_etd_context import build_industry_etd_context
from compute.skill_naming import normalize_skill_name, normalize_sector_name
from config import get_settings

settings = get_settings()
router = APIRouter()


SECTOR_ALIASES = {
    "all": "all",
    "transportation": "transport",
    "transport": "transport",
    "construction": "construction",
    "energy": "energy",
}


def normalize_sector(sector: Optional[str]) -> Optional[str]:
    if not sector:
        return None
    return SECTOR_ALIASES.get(sector.strip().lower(), sector.strip().lower())


def display_sector(sector: str) -> str:
    s = normalize_sector(sector) or sector
    if s == "transport":
        return "Transportation"
    if s == "construction":
        return "Construction"
    if s == "energy":
        return "Energy"
    return sector


async def _invalidate_and_trigger_recompute(
    *,
    db: AsyncSession,
    background_tasks: BackgroundTasks,
    triggered_by: str,
    task_count: int = 0,
) -> Optional[int]:
    await db.execute(update(ComputedResult).values(is_valid=False))
    await db.commit()

    if not settings.auto_recompute_on_push:
        return None

    run = ComputationRun(
        status="pending",
        triggered_by=triggered_by,
        task_count=task_count,
    )
    db.add(run)
    await db.commit()

    from compute.pipeline import run_full_pipeline

    background_tasks.add_task(run_full_pipeline, run.id)
    return run.id


def _task_bridge_is_merged(data: Optional[dict]) -> bool:
    if not data:
        return False
    for cluster in data.get("cluster_summary", []):
        if cluster.get("source_kind") in {"etd", "hybrid"}:
            return True
        if cluster.get("etd_task_count", 0) > 0:
            return True
    return False


# =============================================================================
# Health Check
# =============================================================================


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    """Health check endpoint."""
    try:
        # Test database connection
        await db.execute(select(func.count()).select_from(EmergingTask))
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "database": str(e)}


# =============================================================================
# Tasks CRUD
# =============================================================================


@router.get("/tasks", response_model=TaskListResponse)
async def get_tasks(
    sector: Optional[str] = None,
    validated_only: bool = False,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Get all emerging tasks with optional filtering."""
    sector = normalize_sector(sector)
    query = select(EmergingTask).options(selectinload(EmergingTask.occupation))

    if sector:
        query = query.where(EmergingTask.sector == sector)
    if validated_only:
        query = query.where(EmergingTask.validated == True)

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    # Paginate
    query = query.offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(query)
    tasks = result.scalars().all()

    return TaskListResponse(
        tasks=[
            TaskResponse(
                id=t.id,
                task_statement=t.task_statement,
                domain_source=t.domain_source,
                time_horizon=t.time_horizon,
                soc_code=t.occupation.soc_code if t.occupation else None,
                occupation_title=t.occupation.title if t.occupation else None,
                sector=t.sector or (t.occupation.sector if t.occupation else ""),
                relevance_score=t.relevance_score,
                importance_score=t.importance_score,
                clarity_score=t.clarity_score,
                novelty_score=t.novelty_score,
                overall_score=t.overall_score,
                validated=t.validated,
                cluster_id=t.cluster_id,
                clustered_skill_name=t.clustered_skill_name,
                created_at=t.created_at,
            )
            for t in tasks
        ],
        total=total,
        page=page,
        per_page=per_page,
        has_more=(page * per_page) < total,
    )


@router.get("/tasks/{sector}", response_model=TaskListResponse)
async def get_tasks_by_sector(
    sector: str,
    validated_only: bool = False,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Get emerging tasks for a specific sector."""
    return await get_tasks(
        sector=sector,
        validated_only=validated_only,
        page=page,
        per_page=per_page,
        db=db,
    )


@router.post("/tasks", response_model=TaskPushResponse)
async def push_task(
    task: TaskCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Push a single task to the database and trigger recomputation."""
    return await push_tasks_batch(TaskBatchCreate(tasks=[task]), background_tasks, db)


@router.post("/tasks/batch", response_model=TaskPushResponse)
async def push_tasks_batch(
    batch: TaskBatchCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Push multiple tasks to the database and trigger recomputation.
    This is the main entry point for adding new emerging tasks.
    """
    inserted_ids = []

    for task_data in batch.tasks:
        # Get or create occupation
        occ_result = await db.execute(
            select(Occupation).where(Occupation.soc_code == task_data.soc_code)
        )
        occupation = occ_result.scalar_one_or_none()

        if not occupation:
            raise HTTPException(
                status_code=400,
                detail=f"Occupation with SOC code {task_data.soc_code} not found",
            )

        # Get industry if provided
        industry_id = None
        if task_data.industry_naics:
            ind_result = await db.execute(
                select(Industry).where(Industry.naics_code == task_data.industry_naics)
            )
            industry = ind_result.scalar_one_or_none()
            if industry:
                industry_id = industry.id

        # Get trend if provided
        trend_id = None
        if task_data.trend_name:
            trend_result = await db.execute(
                select(TechnologyTrend).where(
                    TechnologyTrend.name == task_data.trend_name
                )
            )
            trend = trend_result.scalar_one_or_none()
            if trend:
                trend_id = trend.id

        # Create task
        new_task = EmergingTask(
            occupation_id=occupation.id,
            industry_id=industry_id,
            trend_id=trend_id,
            sector=occupation.sector,
            task_statement=task_data.task_statement,
            domain_source=task_data.domain_source,
            time_horizon=task_data.time_horizon,
            relevance_score=task_data.relevance_score,
            importance_score=task_data.importance_score,
            clarity_score=task_data.clarity_score,
            novelty_score=task_data.novelty_score,
            overall_score=task_data.overall_score,
            validated=task_data.validated,
        )
        db.add(new_task)
        await db.flush()
        inserted_ids.append(new_task.id)

    await db.commit()

    run_id = await _invalidate_and_trigger_recompute(
        db=db,
        background_tasks=background_tasks,
        triggered_by="task_push",
        task_count=len(inserted_ids),
    )

    return TaskPushResponse(
        inserted_count=len(inserted_ids),
        status="computing" if settings.auto_recompute_on_push else "ready",
        message=f"Inserted {len(inserted_ids)} task(s). Analysis pipeline triggered.",
        computation_run_id=run_id,
    )


@router.delete("/tasks/{task_id}")
async def delete_task(
    task_id: int, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)
):
    """Delete a task and trigger recomputation."""
    result = await db.execute(select(EmergingTask).where(EmergingTask.id == task_id))
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    await db.delete(task)
    await db.commit()

    await _invalidate_and_trigger_recompute(
        db=db,
        background_tasks=background_tasks,
        triggered_by="task_delete",
    )

    return {"status": "deleted", "task_id": task_id}


# =============================================================================
# Reference Data
# =============================================================================


@router.get("/occupations", response_model=List[OccupationResponse])
async def get_occupations(
    sector: Optional[str] = None, db: AsyncSession = Depends(get_db)
):
    """Get all occupations with optional sector filter."""
    sector = normalize_sector(sector)
    query = select(Occupation)
    if sector:
        query = query.where(Occupation.sector == sector)

    result = await db.execute(query.order_by(Occupation.soc_code))
    occupations = result.scalars().all()

    # Get task counts
    responses = []
    for occ in occupations:
        count_result = await db.execute(
            select(func.count())
            .select_from(EmergingTask)
            .where(EmergingTask.occupation_id == occ.id)
        )
        task_count = count_result.scalar() or 0

        responses.append(
            OccupationResponse(
                id=occ.id,
                soc_code=occ.soc_code,
                title=occ.title,
                sector=occ.sector,
                description=occ.description,
                task_count=task_count,
            )
        )

    return responses


@router.get("/industries", response_model=List[IndustryResponse])
async def get_industries(
    sector: Optional[str] = None, db: AsyncSession = Depends(get_db)
):
    """Get all industries with optional sector filter."""
    sector = normalize_sector(sector)
    query = select(Industry)
    if sector:
        query = query.where(Industry.sector == sector)

    result = await db.execute(query.order_by(Industry.naics_code))
    return result.scalars().all()


@router.get("/tech-trends", response_model=List[TrendResponse])
async def get_tech_trends(db: AsyncSession = Depends(get_db)):
    """Get all technology trends."""
    result = await db.execute(
        select(TechnologyTrend).order_by(TechnologyTrend.category, TechnologyTrend.name)
    )
    trends = result.scalars().all()

    responses = []
    for trend in trends:
        count_result = await db.execute(
            select(func.count())
            .select_from(EmergingTask)
            .where(EmergingTask.trend_id == trend.id)
        )
        task_count = count_result.scalar() or 0

        responses.append(
            TrendResponse(
                id=trend.id,
                name=trend.name,
                category=trend.category,
                description=trend.description,
                task_count=task_count,
            )
        )

    return responses


@router.get("/certifications", response_model=List[CertificationResponse])
async def get_certifications(
    sector: Optional[str] = None, db: AsyncSession = Depends(get_db)
):
    """Get all certifications with optional sector filter."""
    sector = normalize_sector(sector)
    query = select(Certification)
    if sector and sector != "all":
        query = query.where(
            Certification.sector.in_([sector, "all"])
        )

    result = await db.execute(query.order_by(Certification.name))
    return result.scalars().all()


@router.get("/transitions", response_model=List[TransitionResponse])
async def get_transitions(
    archetype: Optional[str] = None, db: AsyncSession = Depends(get_db)
):
    """Get workforce transition pathways."""
    query = select(WorkforceTransition).options(
        selectinload(WorkforceTransition.from_occupation),
        selectinload(WorkforceTransition.to_occupation),
    )

    if archetype:
        query = query.where(WorkforceTransition.archetype == archetype)

    result = await db.execute(query.order_by(WorkforceTransition.archetype))
    transitions = result.scalars().all()

    return [
        TransitionResponse(
            id=t.id,
            archetype=t.archetype,
            from_soc_code=t.from_occupation.soc_code,
            from_title=t.from_occupation.title,
            to_soc_code=t.to_occupation.soc_code,
            to_title=t.to_occupation.title,
            fit_pct=t.fit_pct,
            certs_needed=t.certs_needed,
            certs_held=t.certs_held,
            certs_required=t.certs_required,
            skills_to_learn=t.skills_to_learn,
            skills_to_unlearn=t.skills_to_unlearn,
            time_months=t.time_months,
            timeline_label=t.timeline_label,
            cost_estimate=t.cost_estimate,
            cost_label=t.cost_label,
            fast_track=t.fast_track,
            difficulty=t.difficulty,
        )
        for t in transitions
    ]


# =============================================================================
# Analysis Results (Computed)
# =============================================================================


async def _get_cached_result(
    db: AsyncSession, result_type: str, sector: Optional[str] = None
) -> tuple[Optional[dict], Optional[datetime], bool]:
    """Helper to get cached computation result."""
    query = select(ComputedResult).where(ComputedResult.result_type == result_type)
    if sector:
        query = query.where(ComputedResult.sector == sector)
    else:
        query = query.where(ComputedResult.sector.is_(None))

    result = await db.execute(query)
    cached = result.scalar_one_or_none()

    if cached:
        return cached.data, cached.computed_at, not cached.is_valid
    return None, None, True


@router.get("/analysis/skill-growth", response_model=SkillGrowthResponse)
async def get_skill_growth(
    sector: Optional[str] = None, db: AsyncSession = Depends(get_db)
):
    """Get skill growth projections (LQ-scaled)."""
    sector = normalize_sector(sector)
    data, computed_at, is_stale = await _get_cached_result(db, "skill_growth", sector)

    if data is None:
        # Return empty result if not computed yet
        return SkillGrowthResponse(
            skills=[], computed_at=datetime.utcnow(), is_stale=True, task_count=0
        )

    return SkillGrowthResponse(
        skills=data.get("skills", []),
        computed_at=computed_at,
        is_stale=is_stale,
        task_count=data.get("task_count", 0),
    )


@router.get("/analysis/policy-caveat", response_model=PolicyCaveatResponse)
async def get_policy_caveat(
    sector: Optional[str] = None, db: AsyncSession = Depends(get_db)
):
    """Get policy caveat overlay (CA vs France comparison)."""
    sector = normalize_sector(sector)
    data, computed_at, is_stale = await _get_cached_result(db, "policy_caveat", sector)

    if data is None:
        return PolicyCaveatResponse(
            skills=[], computed_at=datetime.utcnow(), is_stale=True, summary={}
        )

    return PolicyCaveatResponse(
        skills=data.get("skills", []),
        computed_at=computed_at,
        is_stale=is_stale,
        summary=data.get("summary", {}),
    )


@router.get("/analysis/macro-decomp/{sector}", response_model=MacroDecompResponse)
async def get_macro_decomp(sector: str, db: AsyncSession = Depends(get_db)):
    """Get macro decomposition for a sector."""
    sector = normalize_sector(sector) or sector
    data, computed_at, is_stale = await _get_cached_result(db, "macro_decomp", sector)

    if data is None:
        return MacroDecompResponse(
            sector=sector,
            rows=[],
            computed_at=datetime.utcnow(),
            is_stale=True,
            signal_balance_pct=None,
        )

    return MacroDecompResponse(
        sector=sector,
        rows=data.get("rows", []),
        computed_at=computed_at,
        is_stale=is_stale,
        signal_balance_pct=data.get("signal_balance_pct"),
    )


@router.get("/analysis/dci", response_model=DCIResponse)
async def get_dci(db: AsyncSession = Depends(get_db)):
    """Get Direction Consistency Index for all sectors."""
    data, computed_at, is_stale = await _get_cached_result(db, "dci", None)

    if data is None:
        return DCIResponse(sectors=[], computed_at=datetime.utcnow(), is_stale=True)

    sectors = data.get("sectors", [])
    normalized = [
        {
            **s,
            "sector": display_sector(s.get("sector", "")),
        }
        for s in sectors
    ]

    return DCIResponse(sectors=normalized, computed_at=computed_at, is_stale=is_stale)


@router.get("/analysis/task-bridge/{sector}", response_model=TaskBridgeResponse)
async def get_task_bridge(sector: str, db: AsyncSession = Depends(get_db)):
    """Get emerging task to skill bridge for a sector."""
    sector = normalize_sector(sector) or sector
    data, computed_at, is_stale = await _get_cached_result(db, "task_bridge", sector)
    accepted_skills = await load_accepted_skills_for_sector(db, sector)

    if data is None and accepted_skills:
        data = {"sector": sector, "bridges": [], "cluster_summary": []}
        is_stale = True

    if data is None:
        return TaskBridgeResponse(
            sector=sector,
            bridges=[],
            cluster_summary=[],
            computed_at=datetime.utcnow(),
            is_stale=True,
        )

    if accepted_skills and not _task_bridge_is_merged(data):
        data = merge_task_bridge_with_accepted_skills(
            sector=sector,
            base_bridge=data,
            accepted_skills=accepted_skills,
        )

    return TaskBridgeResponse(
        sector=sector,
        bridges=data.get("bridges", []),
        cluster_summary=data.get("cluster_summary", []),
        computed_at=computed_at,
        is_stale=is_stale,
    )


@router.get("/analysis/emerging-skills", response_model=EmergingSkillSummaryResponse)
async def get_emerging_skill_summary(
    sector: Optional[str] = None, db: AsyncSession = Depends(get_db)
):
    """Get merged emerging skill summary across current and accepted ETD skills."""
    normalized_sector = normalize_sector(sector)
    data, computed_at, is_stale = await _get_cached_result(
        db, "emerging_skill_summary", None
    )

    if data is None:
        merged_bridges: dict[str, dict] = {}
        for sector_name in ("construction", "energy", "transport"):
            bridge_data, _, _ = await _get_cached_result(db, "task_bridge", sector_name)
            accepted_skills = await load_accepted_skills_for_sector(db, sector_name)
            if bridge_data is None and not accepted_skills:
                continue
            if bridge_data is None:
                bridge_data = {
                    "sector": sector_name,
                    "bridges": [],
                    "cluster_summary": [],
                }
            if accepted_skills and not _task_bridge_is_merged(bridge_data):
                bridge_data = merge_task_bridge_with_accepted_skills(
                    sector=sector_name,
                    base_bridge=bridge_data,
                    accepted_skills=accepted_skills,
                )
            merged_bridges[sector_name] = bridge_data

        data = build_emerging_skill_summary(merged_bridges)
        computed_at = datetime.utcnow()
        is_stale = True

    skills = data.get("skills", [])
    sector_counts = dict(data.get("sector_counts", {}))

    if normalized_sector:
        filtered_skills = [
            skill
            for skill in skills
            if normalize_sector(skill.get("sector")) == normalized_sector
        ]
        filtered_sector_counts = {
            normalized_sector: sector_counts.get(normalized_sector, len(filtered_skills))
        }
        return EmergingSkillSummaryResponse(
            skills=filtered_skills,
            total_skills=len(filtered_skills),
            sector_counts=filtered_sector_counts,
            computed_at=computed_at,
            is_stale=is_stale,
        )

    return EmergingSkillSummaryResponse(
        skills=skills,
        total_skills=data.get("total_skills", len(skills)),
        sector_counts=sector_counts,
        computed_at=computed_at,
        is_stale=is_stale,
    )


@router.get("/analysis/status", response_model=ComputationStatusResponse)
async def get_computation_status(db: AsyncSession = Depends(get_db)):
    """Get current computation pipeline status."""
    # Get latest computation run
    result = await db.execute(
        select(ComputationRun).order_by(ComputationRun.id.desc()).limit(1)
    )
    latest_run = result.scalar_one_or_none()

    # Get task count
    task_count_result = await db.execute(select(func.count()).select_from(EmergingTask))
    task_count = task_count_result.scalar() or 0

    if latest_run:
        return ComputationStatusResponse(
            status=latest_run.status,
            last_computed=latest_run.completed_at,
            task_count=task_count,
            progress=latest_run.progress,
            current_step=latest_run.current_step,
            error_message=latest_run.error_message,
            triggered_by=latest_run.triggered_by,
        )

    return ComputationStatusResponse(
        status="never_run",
        last_computed=None,
        task_count=task_count,
        progress=None,
        current_step=None,
        error_message=None,
        triggered_by=None,
    )


# =============================================================================
# Admin / Manual Triggers
# =============================================================================


@router.post("/admin/recompute", response_model=ComputationStatusResponse)
async def trigger_recompute(
    background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)
):
    """Manually trigger a full recomputation of all analysis."""
    # Invalidate all cached results
    await db.execute(update(ComputedResult).values(is_valid=False))
    await db.commit()

    # Create computation run
    run = ComputationRun(status="pending", triggered_by="manual")
    db.add(run)
    await db.commit()

    # Trigger background computation
    from compute.pipeline import run_full_pipeline

    background_tasks.add_task(run_full_pipeline, run.id)

    return ComputationStatusResponse(
        status="pending",
        last_computed=None,
        task_count=0,
        progress=0,
        current_step="Initializing...",
        error_message=None,
        triggered_by="manual",
    )


# =============================================================================
# ETD Generation (LLM-powered)
# =============================================================================


@router.post("/etd/generate", response_model=ETDGenerateResponse)
async def generate_tasks(
    request: ETDGenerateRequest, db: AsyncSession = Depends(get_db)
):
    """Generate new emerging tasks using LLM."""
    from compute.etd_generator import generate_emerging_tasks
    import time

    start = time.time()

    try:
        context = await build_industry_etd_context(db, request.industry_naics)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    trend_result = await db.execute(
        select(TechnologyTrend).where(TechnologyTrend.name == request.trend_name)
    )
    trend = trend_result.scalar_one_or_none()
    if not trend:
        raise HTTPException(
            status_code=400, detail=f"Technology trend {request.trend_name} not found"
        )

    tasks = await generate_emerging_tasks(context=context, trend=trend, count=request.count)

    elapsed_ms = int((time.time() - start) * 1000)

    return ETDGenerateResponse(tasks=tasks, generation_time_ms=elapsed_ms)


@router.post("/etd/validate", response_model=ETDValidateResponse)
async def validate_tasks(
    request: ETDValidateRequest, db: AsyncSession = Depends(get_db)
):
    """Validate emerging tasks using LLM."""
    from compute.etd_validator import validate_emerging_tasks, build_validated_skills

    results = await validate_emerging_tasks(request.tasks, db)
    skills = await build_validated_skills(results, db)

    passed = [r for r in results if r.passed]
    failed = [r for r in results if not r.passed]

    return ETDValidateResponse(
        results=results,
        passed_count=len(passed),
        failed_count=len(failed),
        skills=skills,
    )


@router.post("/etd/accept", response_model=ETDAcceptResponse)
async def accept_etd_skills(
    request: ETDAcceptRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Accept ETD-generated skills into the live emerging-skill layer."""
    if not request.skills:
        raise HTTPException(status_code=400, detail="No ETD skills provided")
    if not request.tasks:
        raise HTTPException(status_code=400, detail="No validated ETD tasks provided")

    task_by_fingerprint = {task.task_fingerprint: task for task in request.tasks}
    missing_fingerprints = [
        fingerprint
        for skill in request.skills
        for fingerprint in skill.evidence_fingerprints
        if fingerprint not in task_by_fingerprint
    ]
    if missing_fingerprints:
        raise HTTPException(
            status_code=400,
            detail=f"Missing ETD task fingerprints: {missing_fingerprints[:5]}",
        )

    trend_cache: dict[str, Optional[TechnologyTrend]] = {}
    industry_cache: dict[str, Optional[Industry]] = {}

    async def resolve_trend(trend_name: Optional[str]) -> Optional[TechnologyTrend]:
        if not trend_name:
            return None
        if trend_name not in trend_cache:
            trend_result = await db.execute(
                select(TechnologyTrend).where(TechnologyTrend.name == trend_name)
            )
            trend_cache[trend_name] = trend_result.scalar_one_or_none()
        return trend_cache[trend_name]

    async def resolve_industry(industry_naics: Optional[str]) -> Optional[Industry]:
        if not industry_naics:
            return None
        if industry_naics not in industry_cache:
            industry_result = await db.execute(
                select(Industry).where(Industry.naics_code == industry_naics)
            )
            industry_cache[industry_naics] = industry_result.scalar_one_or_none()
        return industry_cache[industry_naics]

    inserted_count = 0
    accepted_skill_ids: set[int] = set()

    for skill_input in request.skills:
        evidence_inputs = [
            task_by_fingerprint[fingerprint]
            for fingerprint in skill_input.evidence_fingerprints
        ]
        if not evidence_inputs:
            raise HTTPException(
                status_code=400,
                detail=f"Skill {skill_input.skill_name} has no supporting ETD evidence",
            )
        first_task = evidence_inputs[0].task
        industry = await resolve_industry(first_task.industry_naics)
        if industry is None:
            raise HTTPException(
                status_code=400,
                detail=f"Industry with NAICS {first_task.industry_naics} not found",
            )
        trend = await resolve_trend(first_task.trend_name)
        if trend is None:
            raise HTTPException(
                status_code=400,
                detail=f"Technology trend {first_task.trend_name} not found",
            )
        sector = normalize_sector_name(first_task.sector or industry.sector)

        canonical_name = await canonicalize_etd_skill_name(
            sector=sector,
            proposed_label=skill_input.skill_name,
            raw_label=skill_input.raw_skill_name,
            top_keywords=skill_input.top_keywords,
            evidence_tasks=[entry.task.task_statement for entry in evidence_inputs],
        )
        normalized_name = normalize_skill_name(canonical_name)

        existing_skill_result = await db.execute(
            select(AcceptedEmergingSkill)
            .where(AcceptedEmergingSkill.sector == sector)
            .where(AcceptedEmergingSkill.normalized_skill_name == normalized_name)
            .options(selectinload(AcceptedEmergingSkill.tasks))
        )
        accepted_skill = existing_skill_result.scalars().first()

        existing_task_count = len(accepted_skill.tasks) if accepted_skill else 0
        new_task_count = len(evidence_inputs)
        weighted_score = (
            ((accepted_skill.average_score or 0.0) * existing_task_count)
            + (skill_input.average_score * new_task_count)
        ) / max(existing_task_count + new_task_count, 1)

        if accepted_skill is None:
            accepted_skill = AcceptedEmergingSkill(
                sector=sector,
                canonical_skill_name=canonical_name,
                normalized_skill_name=normalized_name,
                raw_skill_name=skill_input.raw_skill_name or skill_input.skill_name,
                source="etd",
                top_keywords=skill_input.top_keywords[:6],
                average_score=round(weighted_score, 2),
                industry_id=industry.id if industry else None,
                trend_id=trend.id if trend else None,
            )
            db.add(accepted_skill)
            await db.flush()
        else:
            accepted_skill.canonical_skill_name = canonical_name
            accepted_skill.raw_skill_name = (
                skill_input.raw_skill_name
                or accepted_skill.raw_skill_name
                or skill_input.skill_name
            )
            accepted_skill.top_keywords = merge_keyword_lists(
                list(accepted_skill.top_keywords or []),
                skill_input.top_keywords,
                limit=6,
            )
            accepted_skill.average_score = round(weighted_score, 2)
            if accepted_skill.industry_id is None and industry is not None:
                accepted_skill.industry_id = industry.id
            if accepted_skill.trend_id is None and trend is not None:
                accepted_skill.trend_id = trend.id

        accepted_skill_ids.add(accepted_skill.id)

        for evidence in evidence_inputs:
            task_data = evidence.task
            task_trend = await resolve_trend(task_data.trend_name)
            task_industry = await resolve_industry(task_data.industry_naics)
            task_sector = normalize_sector_name(task_data.sector or industry.sector)
            if task_industry is None:
                raise HTTPException(
                    status_code=400,
                    detail=f"Industry with NAICS {task_data.industry_naics} not found",
                )
            if task_trend is None:
                raise HTTPException(
                    status_code=400,
                    detail=f"Technology trend {task_data.trend_name} not found",
                )

            existing_task_query = (
                select(EmergingTask)
                .where(EmergingTask.sector == task_sector)
                .where(EmergingTask.task_statement == task_data.task_statement)
                .where(EmergingTask.domain_source == task_data.domain_source)
            )
            if task_industry is None:
                existing_task_query = existing_task_query.where(
                    EmergingTask.industry_id.is_(None)
                )
            else:
                existing_task_query = existing_task_query.where(
                    EmergingTask.industry_id == task_industry.id
                )
            if task_trend is None:
                existing_task_query = existing_task_query.where(
                    EmergingTask.trend_id.is_(None)
                )
            else:
                existing_task_query = existing_task_query.where(
                    EmergingTask.trend_id == task_trend.id
                )

            existing_task_result = await db.execute(
                existing_task_query.order_by(EmergingTask.id.asc())
            )
            existing_task = existing_task_result.scalars().first()

            if existing_task is None:
                existing_task = EmergingTask(
                    occupation_id=None,
                    industry_id=task_industry.id if task_industry else None,
                    trend_id=task_trend.id if task_trend else None,
                    sector=task_sector,
                    accepted_skill_id=accepted_skill.id,
                    task_statement=task_data.task_statement,
                    domain_source=task_data.domain_source,
                    time_horizon=task_data.time_horizon,
                    relevance_score=task_data.relevance_score,
                    importance_score=task_data.importance_score,
                    clarity_score=task_data.clarity_score,
                    novelty_score=task_data.novelty_score,
                    overall_score=evidence.overall_score,
                    validated=True,
                    validation_notes=evidence.feedback,
                    cluster_id=None,
                    clustered_skill_name=canonical_name,
                )
                db.add(existing_task)
                inserted_count += 1
            else:
                if existing_task.sector is None:
                    existing_task.sector = task_sector
                existing_task.industry_id = task_industry.id if task_industry else None
                existing_task.trend_id = task_trend.id if task_trend else None
                existing_task.accepted_skill_id = accepted_skill.id
                existing_task.time_horizon = task_data.time_horizon
                existing_task.relevance_score = task_data.relevance_score
                existing_task.importance_score = task_data.importance_score
                existing_task.clarity_score = task_data.clarity_score
                existing_task.novelty_score = task_data.novelty_score
                existing_task.overall_score = evidence.overall_score
                existing_task.validated = True
                existing_task.validation_notes = evidence.feedback
                existing_task.cluster_id = None
                existing_task.clustered_skill_name = canonical_name

    await db.commit()

    run_id = await _invalidate_and_trigger_recompute(
        db=db,
        background_tasks=background_tasks,
        triggered_by="etd_accept",
        task_count=inserted_count,
    )

    return ETDAcceptResponse(
        inserted_count=inserted_count,
        accepted_skill_count=len(accepted_skill_ids),
        status="computing" if settings.auto_recompute_on_push else "ready",
        message=(
            f"Accepted {len(accepted_skill_ids)} ETD skill(s) and linked "
            f"{len(request.tasks)} validated task evidence row(s)."
        ),
        computation_run_id=run_id,
    )
