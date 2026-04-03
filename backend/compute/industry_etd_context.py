"""
Helpers for building industry-first ETD generation and validation context.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.models import Industry, Occupation


@dataclass(slots=True)
class RepresentativeRoleFamily:
    soc_code: str
    title: str
    projected_openings: int
    ca_employment: int


@dataclass(slots=True)
class IndustryETDContext:
    industry_id: int
    naics_code: str
    industry_name: str
    sector: str
    representative_roles: list[RepresentativeRoleFamily]

    def role_family_lines(self) -> str:
        if not self.representative_roles:
            return "- No representative role families available"
        return "\n".join(
            f"- {role.title} ({role.soc_code})"
            for role in self.representative_roles
        )


def _role_sort_key(occupation: Occupation) -> tuple[int, int, str, str]:
    best_projected_openings = 0
    best_ca_employment = 0
    for record in occupation.employment_data:
        projected = int(record.projected_openings or 0)
        ca_employment = int(record.ca_employment or 0)
        if projected > best_projected_openings:
            best_projected_openings = projected
        if ca_employment > best_ca_employment:
            best_ca_employment = ca_employment

    return (
        -best_projected_openings,
        -best_ca_employment,
        occupation.title.lower(),
        occupation.soc_code,
    )


async def build_industry_etd_context(
    db: AsyncSession, industry_naics: str, limit: int = 6
) -> IndustryETDContext:
    industry_result = await db.execute(
        select(Industry).where(Industry.naics_code == industry_naics)
    )
    industry = industry_result.scalar_one_or_none()
    if industry is None:
        raise ValueError(f"Industry with NAICS {industry_naics} not found")

    occupations_result = await db.execute(
        select(Occupation)
        .where(Occupation.sector == industry.sector)
        .options(selectinload(Occupation.employment_data))
        .order_by(Occupation.soc_code.asc())
    )
    occupations = occupations_result.scalars().all()
    ranked_occupations = sorted(occupations, key=_role_sort_key)

    representative_roles = [
        RepresentativeRoleFamily(
            soc_code=occupation.soc_code,
            title=occupation.title,
            projected_openings=max(
                (int(record.projected_openings or 0) for record in occupation.employment_data),
                default=0,
            ),
            ca_employment=max(
                (int(record.ca_employment or 0) for record in occupation.employment_data),
                default=0,
            ),
        )
        for occupation in ranked_occupations[:limit]
    ]

    return IndustryETDContext(
        industry_id=industry.id,
        naics_code=industry.naics_code,
        industry_name=industry.name,
        sector=industry.sector,
        representative_roles=representative_roles,
    )
