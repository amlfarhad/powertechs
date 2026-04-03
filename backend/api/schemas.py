"""
Pydantic schemas for API request/response validation.
"""

from datetime import datetime
from typing import Optional, List, Any

from pydantic import BaseModel, Field


# =============================================================================
# Task Schemas
# =============================================================================


class TaskBase(BaseModel):
    """Base task schema with common fields."""

    task_statement: str = Field(..., min_length=10, max_length=1000)
    domain_source: str = Field(..., min_length=2, max_length=50)
    time_horizon: Optional[str] = Field(None, pattern="^(near|mid|far)$")


class TaskCreate(TaskBase):
    """Schema for creating a new task."""

    soc_code: str = Field(..., description="O*NET-SOC code for the occupation")
    industry_naics: Optional[str] = Field(
        None, description="NAICS code for the industry"
    )
    trend_name: Optional[str] = Field(None, description="Technology trend name")

    # Optional validation scores (can be computed later)
    relevance_score: Optional[float] = Field(None, ge=1.0, le=5.0)
    importance_score: Optional[float] = Field(None, ge=1.0, le=5.0)
    clarity_score: Optional[float] = Field(None, ge=1.0, le=5.0)
    novelty_score: Optional[float] = Field(None, ge=1.0, le=5.0)
    overall_score: Optional[float] = Field(None, ge=1.0, le=5.0)
    validated: bool = False


class TaskBatchCreate(BaseModel):
    """Schema for creating multiple tasks at once."""

    tasks: List[TaskCreate]


class TaskResponse(BaseModel):
    """Schema for task response."""

    id: int
    task_statement: str
    domain_source: str
    time_horizon: Optional[str]

    # Occupation info
    soc_code: Optional[str]
    occupation_title: Optional[str]
    sector: str

    # Scores
    relevance_score: Optional[float]
    importance_score: Optional[float]
    clarity_score: Optional[float]
    novelty_score: Optional[float]
    overall_score: Optional[float]
    validated: bool

    # Clustering (from computation)
    cluster_id: Optional[int]
    clustered_skill_name: Optional[str]

    # Metadata
    created_at: datetime

    class Config:
        from_attributes = True


class TaskListResponse(BaseModel):
    """Paginated task list response."""

    tasks: List[TaskResponse]
    total: int
    page: int
    per_page: int
    has_more: bool


# =============================================================================
# Reference Data Schemas
# =============================================================================


class OccupationResponse(BaseModel):
    """Occupation response schema."""

    id: int
    soc_code: str
    title: str
    sector: str
    description: Optional[str]
    task_count: Optional[int] = None

    class Config:
        from_attributes = True


class IndustryResponse(BaseModel):
    """Industry response schema."""

    id: int
    naics_code: str
    name: str
    sector: str
    description: Optional[str]

    class Config:
        from_attributes = True


class TrendResponse(BaseModel):
    """Technology trend response schema."""

    id: int
    name: str
    category: str
    description: Optional[str]
    task_count: Optional[int] = None

    class Config:
        from_attributes = True


class CertificationResponse(BaseModel):
    """Certification response schema."""

    id: int
    name: str
    provider: Optional[str]
    sector: str
    skills_covered: Optional[List[str]]
    url: Optional[str]
    cost_estimate: Optional[float]
    duration_hours: Optional[int]
    cost_label: Optional[str]
    duration_label: Optional[str]
    fast_track: Optional[str]
    description: Optional[str]

    class Config:
        from_attributes = True


class TransitionResponse(BaseModel):
    """Workforce transition response schema."""

    id: int
    archetype: str
    from_soc_code: str
    from_title: str
    to_soc_code: str
    to_title: str
    fit_pct: Optional[int]
    certs_needed: Optional[int]
    certs_held: Optional[List[str]]
    certs_required: Optional[List[str]]
    skills_to_learn: Optional[List[str]]
    skills_to_unlearn: Optional[List[str]]
    time_months: Optional[int]
    timeline_label: Optional[str]
    cost_estimate: Optional[float]
    cost_label: Optional[str]
    fast_track: Optional[str]
    difficulty: Optional[str]

    class Config:
        from_attributes = True


# =============================================================================
# Analysis Results Schemas
# =============================================================================


class SkillGrowthItem(BaseModel):
    """Single skill growth projection."""

    skill_name: str
    ca_scaled_growth_pct: float
    lq: Optional[float]
    direction: str  # "growth" or "decline"
    sector: Optional[str] = None
    contributing_occupations: Optional[List[str]] = None


class SkillGrowthResponse(BaseModel):
    """Skill growth projections response."""

    skills: List[SkillGrowthItem]
    computed_at: datetime
    is_stale: bool = False
    task_count: int


class PolicyCaveatItem(BaseModel):
    """Single skill with policy caveat overlay."""

    skill_name: str
    ca_growth_pct: float
    ca_direction: str
    fr_contribution_pct: Optional[float]
    fr_direction: Optional[str]
    caveat_flag: str  # Robust Growth, Policy-Sensitive Growth, etc.
    macro_skill: Optional[str]
    sector: Optional[str] = None


class PolicyCaveatResponse(BaseModel):
    """Policy caveat overlay response."""

    skills: List[PolicyCaveatItem]
    computed_at: datetime
    is_stale: bool = False
    summary: dict  # Counts by caveat_flag


class MacroDecompItem(BaseModel):
    """Macro decomposition row."""

    subsector: str
    scale_effect: float
    mix_effect: float
    total_change: float
    contribution_pct: Optional[float]
    growth_index: Optional[float] = None
    transition_index: Optional[float] = None


class MacroDecompResponse(BaseModel):
    """Macro decomposition response for a sector."""

    sector: str
    rows: List[MacroDecompItem]
    computed_at: datetime
    is_stale: bool = False
    signal_balance_pct: Optional[float]


class DCIItem(BaseModel):
    """Direction Consistency Index for a sector."""

    sector: str
    positive_signal_mass: float
    negative_signal_mass: float
    dci: float  # -100 to +100
    interpretation: str  # "Net Growth", "Net Decline", "Mixed"


class DCIResponse(BaseModel):
    """Direction Consistency Index response."""

    sectors: List[DCIItem]
    computed_at: datetime
    is_stale: bool = False


class TaskBridgeItem(BaseModel):
    """Emerging task to skill bridge."""

    task_id: int
    task_statement: str
    soc_code: str
    occupation_title: str
    domain_source: str
    cluster_id: int
    clustered_skill_name: str
    source_kind: str = "current"
    source_label: Optional[str] = None


class ClusterSummaryItem(BaseModel):
    """Emerging skill cluster summary."""

    cluster_id: int
    skill_name: str
    task_count: int
    top_keywords: List[str]
    source_kind: str = "current"
    source_label: Optional[str] = None
    current_task_count: int = 0
    etd_task_count: int = 0


class TaskBridgeResponse(BaseModel):
    """Task bridge response for a sector."""

    sector: str
    bridges: List[TaskBridgeItem]
    cluster_summary: List[ClusterSummaryItem]
    computed_at: datetime
    is_stale: bool = False


class EmergingSkillSummaryItem(BaseModel):
    """Merged emerging skill summary row."""

    sector: str
    skill_name: str
    task_count: int
    top_keywords: List[str]
    source_kind: str = "current"
    source_label: Optional[str] = None
    current_task_count: int = 0
    etd_task_count: int = 0


class EmergingSkillSummaryResponse(BaseModel):
    """Merged emerging skill summary response."""

    skills: List[EmergingSkillSummaryItem]
    total_skills: int
    sector_counts: dict
    computed_at: datetime
    is_stale: bool = False


# =============================================================================
# Computation Status Schemas
# =============================================================================


class ComputationStatusResponse(BaseModel):
    """Computation pipeline status."""

    status: str  # pending, running, completed, failed
    last_computed: Optional[datetime]
    task_count: int
    progress: Optional[int]  # 0-100
    current_step: Optional[str]
    error_message: Optional[str]
    triggered_by: Optional[str]


# =============================================================================
# ETD Generation Schemas
# =============================================================================


class ETDGenerateRequest(BaseModel):
    """Request to generate new emerging tasks."""

    industry_naics: str
    trend_name: str
    count: int = Field(5, ge=1, le=20)


class ETDTaskCandidate(TaskBase):
    """Industry-first ETD task candidate."""

    sector: str = Field(..., pattern="^(construction|energy|transport)$")
    industry_naics: str
    trend_name: str

    relevance_score: Optional[float] = Field(None, ge=1.0, le=5.0)
    importance_score: Optional[float] = Field(None, ge=1.0, le=5.0)
    clarity_score: Optional[float] = Field(None, ge=1.0, le=5.0)
    novelty_score: Optional[float] = Field(None, ge=1.0, le=5.0)
    overall_score: Optional[float] = Field(None, ge=1.0, le=5.0)
    validated: bool = False


class ETDGenerateResponse(BaseModel):
    """Response with generated tasks."""

    tasks: List[ETDTaskCandidate]
    generation_time_ms: int


class ETDValidateRequest(BaseModel):
    """Request to validate tasks."""

    tasks: List[ETDTaskCandidate]


class ETDValidationResult(BaseModel):
    """Validation result for a single task."""

    task_fingerprint: str
    task: ETDTaskCandidate
    scores: dict
    overall_score: float
    passed: bool
    feedback: Optional[str]


class ETDSkillEvidence(BaseModel):
    """Supporting task evidence behind a generated skill."""

    task_fingerprint: str
    task_statement: str
    domain_source: str
    time_horizon: Optional[str]
    overall_score: float
    feedback: Optional[str]


class ETDGeneratedSkill(BaseModel):
    """Skill-first ETD output grouped from validated tasks."""

    cluster_id: int
    skill_name: str
    raw_skill_name: Optional[str] = None
    task_count: int
    top_keywords: List[str]
    average_score: float
    evidence: List[ETDSkillEvidence]
    unmapped: bool = False


class ETDValidateResponse(BaseModel):
    """Response with validation results."""

    results: List[ETDValidationResult]
    passed_count: int
    failed_count: int
    skills: List[ETDGeneratedSkill]


class ETDAcceptTask(BaseModel):
    """Validated ETD task ready for acceptance."""

    task_fingerprint: str
    task: ETDTaskCandidate
    scores: dict
    overall_score: float
    feedback: Optional[str]


class ETDAcceptSkill(BaseModel):
    """Accepted ETD skill group."""

    cluster_id: int
    skill_name: str
    raw_skill_name: Optional[str] = None
    top_keywords: List[str]
    average_score: float
    evidence_fingerprints: List[str]


class ETDAcceptRequest(BaseModel):
    """Request to accept ETD skills into the live skill layer."""

    tasks: List[ETDAcceptTask]
    skills: List[ETDAcceptSkill]


class ETDAcceptResponse(BaseModel):
    """Response when ETD skills are accepted into the platform."""

    inserted_count: int
    accepted_skill_count: int
    status: str
    message: str
    computation_run_id: Optional[int]


# =============================================================================
# Push Response
# =============================================================================


class TaskPushResponse(BaseModel):
    """Response when tasks are pushed to database."""

    inserted_count: int
    status: str  # "computing" or "ready"
    message: str
    computation_run_id: Optional[int]
