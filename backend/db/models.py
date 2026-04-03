"""
SQLAlchemy models for Dynamic PowerTechsOS.

This schema supports:
- Emerging tasks database
- Occupations and industries (NAICS/SOC)
- Technology trends
- Certifications and workforce transitions
- Computed analysis results (cached)
- Employment data for LQ calculations
- France macro decomposition for policy caveat
"""

from datetime import datetime
from typing import Optional, List

from sqlalchemy import (
    String,
    Text,
    Integer,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    JSON,
    Index,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.sql import func


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


# =============================================================================
# Core Data Tables
# =============================================================================


class Industry(Base):
    """Industry classification based on NAICS codes."""

    __tablename__ = "industries"

    id: Mapped[int] = mapped_column(primary_key=True)
    naics_code: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    name: Mapped[str] = mapped_column(Text)
    sector: Mapped[str] = mapped_column(
        String(50), index=True
    )  # transport, energy, construction
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    tasks: Mapped[List["EmergingTask"]] = relationship(back_populates="industry")

    def __repr__(self):
        return f"<Industry {self.naics_code}: {self.name}>"


class Occupation(Base):
    """Occupation classification based on O*NET-SOC codes."""

    __tablename__ = "occupations"

    id: Mapped[int] = mapped_column(primary_key=True)
    soc_code: Mapped[str] = mapped_column(String(15), unique=True, index=True)
    title: Mapped[str] = mapped_column(Text)
    sector: Mapped[str] = mapped_column(String(50), index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    tasks: Mapped[List["EmergingTask"]] = relationship(back_populates="occupation")
    employment_data: Mapped[List["EmploymentData"]] = relationship(
        back_populates="occupation"
    )

    def __repr__(self):
        return f"<Occupation {self.soc_code}: {self.title}>"


class TechnologyTrend(Base):
    """Technology trends driving workforce changes."""

    __tablename__ = "technology_trends"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)
    category: Mapped[str] = mapped_column(String(100), index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    tasks: Mapped[List["EmergingTask"]] = relationship(back_populates="trend")

    def __repr__(self):
        return f"<TechnologyTrend {self.name}>"


class EmergingTask(Base):
    """
    Emerging task statements generated and validated by the ETD pipeline.
    This is the core data that drives all downstream computations.
    """

    __tablename__ = "emerging_tasks"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Foreign keys
    occupation_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("occupations.id"), nullable=True, index=True
    )
    industry_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("industries.id"), nullable=True, index=True
    )
    trend_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("technology_trends.id"), nullable=True, index=True
    )
    accepted_skill_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("accepted_emerging_skills.id"), nullable=True, index=True
    )

    # Task content
    sector: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    task_statement: Mapped[str] = mapped_column(Text)
    domain_source: Mapped[str] = mapped_column(String(50))  # AI/ML, Automation, etc.

    # Scoring
    relevance_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    importance_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    clarity_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    novelty_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    overall_score: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True, index=True
    )

    # Time horizon
    time_horizon: Mapped[Optional[str]] = mapped_column(String(20))  # near, mid, far

    # Validation status
    validated: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    validation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Clustering (computed)
    cluster_id: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True, index=True
    )
    clustered_skill_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    occupation: Mapped[Optional["Occupation"]] = relationship(back_populates="tasks")
    industry: Mapped[Optional["Industry"]] = relationship(back_populates="tasks")
    trend: Mapped[Optional["TechnologyTrend"]] = relationship(back_populates="tasks")
    accepted_skill: Mapped[Optional["AcceptedEmergingSkill"]] = relationship(
        back_populates="tasks"
    )

    __table_args__ = (Index("ix_emerging_tasks_sector_validated", "validated"),)

    def __repr__(self):
        return f"<EmergingTask {self.id}: {self.task_statement[:50]}...>"


class AcceptedEmergingSkill(Base):
    """Accepted ETD-origin emerging skills persisted as first-class records."""

    __tablename__ = "accepted_emerging_skills"

    id: Mapped[int] = mapped_column(primary_key=True)
    sector: Mapped[str] = mapped_column(String(50), index=True)
    canonical_skill_name: Mapped[str] = mapped_column(Text)
    normalized_skill_name: Mapped[str] = mapped_column(String(255), index=True)
    raw_skill_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(20), default="etd", index=True)
    top_keywords: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    average_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    occupation_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("occupations.id"), nullable=True, index=True
    )
    industry_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("industries.id"), nullable=True, index=True
    )
    trend_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("technology_trends.id"), nullable=True, index=True
    )

    accepted_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    occupation: Mapped[Optional["Occupation"]] = relationship()
    industry: Mapped[Optional["Industry"]] = relationship()
    trend: Mapped[Optional["TechnologyTrend"]] = relationship()
    tasks: Mapped[List["EmergingTask"]] = relationship(back_populates="accepted_skill")

    __table_args__ = (
        UniqueConstraint(
            "sector",
            "normalized_skill_name",
            name="uq_accepted_skill_sector_normalized",
        ),
    )

    def __repr__(self):
        return f"<AcceptedEmergingSkill {self.sector}: {self.canonical_skill_name}>"


class Certification(Base):
    """Professional certifications mapped to skills."""

    __tablename__ = "certifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)
    provider: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sector: Mapped[str] = mapped_column(String(50), index=True)
    skills_covered: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cost_estimate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    duration_hours: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost_label: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_label: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fast_track: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    def __repr__(self):
        return f"<Certification {self.name}>"


class WorkforceTransition(Base):
    """Workforce transition pathways between occupations."""

    __tablename__ = "workforce_transitions"

    id: Mapped[int] = mapped_column(primary_key=True)
    archetype: Mapped[str] = mapped_column(
        String(100), index=True
    )  # e.g., "Coal Miners"
    from_occupation_id: Mapped[int] = mapped_column(ForeignKey("occupations.id"))
    to_occupation_id: Mapped[int] = mapped_column(ForeignKey("occupations.id"))

    fit_pct: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    certs_needed: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    certs_held: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    certs_required: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    skills_to_learn: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    skills_to_unlearn: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    time_months: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    timeline_label: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    cost_estimate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cost_label: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fast_track: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    difficulty: Mapped[Optional[str]] = mapped_column(
        String(20), nullable=True
    )  # low, medium, high

    # Relationships
    from_occupation: Mapped["Occupation"] = relationship(
        foreign_keys=[from_occupation_id]
    )
    to_occupation: Mapped["Occupation"] = relationship(foreign_keys=[to_occupation_id])

    def __repr__(self):
        return f"<WorkforceTransition {self.archetype}: {self.from_occupation_id} -> {self.to_occupation_id}>"


# =============================================================================
# Employment & Economic Data
# =============================================================================


class EmploymentData(Base):
    """Employment data for LQ calculations (BLS OEWS)."""

    __tablename__ = "employment_data"

    id: Mapped[int] = mapped_column(primary_key=True)
    occupation_id: Mapped[int] = mapped_column(ForeignKey("occupations.id"), index=True)
    year: Mapped[int] = mapped_column(Integer, index=True)

    ca_employment: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    national_employment: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    projected_openings: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Location Quotient (computed)
    lq: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Relationships
    occupation: Mapped["Occupation"] = relationship(back_populates="employment_data")

    __table_args__ = (
        UniqueConstraint("occupation_id", "year", name="uq_employment_occ_year"),
    )


class FranceMacroDecomp(Base):
    """France macro decomposition data for policy caveat overlay."""

    __tablename__ = "france_macro_decomp"

    id: Mapped[int] = mapped_column(primary_key=True)
    sector: Mapped[str] = mapped_column(String(50), index=True)
    subsector: Mapped[str] = mapped_column(Text)

    scale_effect: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mix_effect: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_change: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    contribution_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)


class PolicyCaveatOverlay(Base):
    """Pre-computed policy caveat overlay data from external analysis."""

    __tablename__ = "policy_caveat_overlay"

    id: Mapped[int] = mapped_column(primary_key=True)
    sector: Mapped[str] = mapped_column(String(50), index=True)
    skill_name: Mapped[str] = mapped_column(Text, index=True)

    # CA growth metrics
    ca_growth_pct: Mapped[float] = mapped_column(Float)
    ca_direction: Mapped[str] = mapped_column(String(20))  # Growth, Decline, Flat

    # France mapping
    mapped_macro_skill: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fr_contribution_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fr_direction: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    # Policy caveat classification
    caveat_flag: Mapped[str] = mapped_column(String(50), index=True)
    # "Robust Growth", "Robust Decline", "Policy-Sensitive Growth", "Policy-Sensitive Decline", "Mixed/Flat"

    # Mapping metadata
    mapping_status: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    mapping_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint("sector", "skill_name", name="uq_policy_caveat_sector_skill"),
    )


# =============================================================================
# Computed Results (Cache)
# =============================================================================


class ComputedResult(Base):
    """
    Cached computation results.
    Invalidated when underlying data changes (e.g., new tasks pushed).
    """

    __tablename__ = "computed_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    result_type: Mapped[str] = mapped_column(String(50), index=True)
    # Types: skill_growth, policy_caveat, macro_decomp, dci, task_bridge, certification_map

    sector: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    data: Mapped[dict] = mapped_column(JSON)

    computed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    computation_run_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("computation_runs.id"), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("result_type", "sector", name="uq_result_type_sector"),
    )


class ComputationRun(Base):
    """Tracks computation pipeline runs."""

    __tablename__ = "computation_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    # Status: pending, running, completed, failed

    triggered_by: Mapped[str] = mapped_column(
        String(50)
    )  # task_push, manual, scheduled
    task_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    progress: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 0-100
    current_step: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Results
    results: Mapped[List["ComputedResult"]] = relationship(backref="computation_run")

    def __repr__(self):
        return f"<ComputationRun {self.id}: {self.status}>"
