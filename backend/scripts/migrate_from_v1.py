"""
Data migration script to import data from PowerTechsOS v1 into PostgreSQL.

This script reads:
- TypeScript data files from powertechs_os/frontend/src/data/
- SQLite database from emerging_tasks_db/database/etd.db
- CSV files for employment and France macro decomposition

Usage:
    python scripts/migrate_from_v1.py
"""

import os
import sys
import json
import re
import csv
import sqlite3
from math import ceil
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from db.models import (
    Base,
    Industry,
    Occupation,
    TechnologyTrend,
    EmergingTask,
    Certification,
    WorkforceTransition,
    EmploymentData,
    FranceMacroDecomp,
)
from config import get_settings

settings = get_settings()

# Paths - check for Docker mount first, then local paths
DOCKER_V1_ROOT = Path("/v1_data")
LOCAL_V1_ROOT = Path(__file__).parent.parent.parent.parent

if DOCKER_V1_ROOT.exists():
    PROJECT_ROOT = DOCKER_V1_ROOT
    V1_FRONTEND_DATA = PROJECT_ROOT / "powertechs_os" / "frontend" / "src" / "data"
    V1_ETD_DB = PROJECT_ROOT / "emerging_tasks_db" / "database" / "etd.db"
    V1_CSV_DIR = PROJECT_ROOT / "powertechs_autopilot"
else:
    PROJECT_ROOT = LOCAL_V1_ROOT
    V1_FRONTEND_DATA = PROJECT_ROOT / "powertechs_os" / "frontend" / "src" / "data"
    V1_ETD_DB = PROJECT_ROOT / "emerging_tasks_db" / "database" / "etd.db"
    V1_CSV_DIR = PROJECT_ROOT / "powertechs_autopilot"


def parse_typescript_array(ts_content: str, var_name: str) -> list:
    """Extract a TypeScript array/object from file content."""
    # Find the export
    pattern = rf"export\s+const\s+{var_name}\s*[:\s\w\[\]<>]*=\s*(\[[\s\S]*?\]);"
    match = re.search(pattern, ts_content)

    if not match:
        print(f"Warning: Could not find {var_name} in TypeScript content")
        return []

    # Convert TypeScript to JSON-ish format
    ts_array = match.group(1)

    # Clean up TypeScript-specific syntax
    ts_array = re.sub(r"//.*$", "", ts_array, flags=re.MULTILINE)  # Remove comments
    ts_array = re.sub(r",(\s*[\]\}])", r"\1", ts_array)  # Remove trailing commas

    # Handle unquoted keys
    ts_array = re.sub(r"(\w+):", r'"\1":', ts_array)

    try:
        return json.loads(ts_array)
    except json.JSONDecodeError as e:
        print(f"Warning: Could not parse {var_name}: {e}")
        return []


SECTOR_NORMALIZATION = {
    "transportation": "transport",
    "transport": "transport",
    "construction": "construction",
    "energy": "energy",
    "all": "all",
}


def normalize_sector(sector: str | None, default: str = "energy") -> str:
    if not sector:
        return default
    return SECTOR_NORMALIZATION.get(sector.strip().lower(), sector.strip().lower())


def parse_money_estimate(value: str | None) -> float | None:
    """Convert strings like '$75-$300' or 'Employer-sponsored' into a numeric estimate."""
    if not value:
        return None

    cleaned = value.strip()
    if not cleaned or any(
        token in cleaned.lower() for token in ["employer-sponsored", "earn-while-learn"]
    ):
        return 0.0

    amounts = [float(num.replace(",", "")) for num in re.findall(r"\$?([\d,]+(?:\.\d+)?)", cleaned)]
    if not amounts:
        return None
    if len(amounts) == 1:
        return amounts[0]
    return round(sum(amounts) / len(amounts), 2)


def parse_duration_hours(value: str | None) -> int | None:
    """Convert labels like '10 hrs online' or '3-4 days' to approximate hours."""
    if not value:
        return None

    cleaned = value.strip().lower()
    if not cleaned:
        return None
    if "self-study" in cleaned or "exam" == cleaned or "prep" in cleaned:
        return None

    values = [float(num) for num in re.findall(r"(\d+(?:\.\d+)?)", cleaned)]
    if not values:
        return None

    avg = sum(values) / len(values)
    if "hr" in cleaned:
        return ceil(avg)
    if "day" in cleaned:
        return ceil(avg * 8)
    if "week" in cleaned:
        return ceil(avg * 40)
    if "month" in cleaned or "mo" in cleaned:
        return ceil(avg * 160)
    if "year" in cleaned or "yr" in cleaned:
        return ceil(avg * 2080)
    return ceil(avg)


def parse_duration_months(value: str | None) -> int | None:
    """Convert labels like '2 mo' or '6-12 months' to approximate month counts."""
    if not value:
        return None

    cleaned = value.strip().lower()
    values = [float(num) for num in re.findall(r"(\d+(?:\.\d+)?)", cleaned)]
    if not values:
        return None

    avg = sum(values) / len(values)
    if "year" in cleaned or "yr" in cleaned:
        return ceil(avg * 12)
    if "week" in cleaned:
        return max(1, ceil(avg / 4))
    if "day" in cleaned:
        return max(1, ceil(avg / 30))
    return ceil(avg)


def infer_difficulty(months: int | None, certs_needed: int | None, fit_pct: int | None) -> str | None:
    if months is None and certs_needed is None and fit_pct is None:
        return None
    if (months or 0) >= 24 or (certs_needed or 0) >= 3 or (fit_pct or 100) < 65:
        return "High"
    if (months or 0) >= 6 or (certs_needed or 0) >= 2 or (fit_pct or 100) < 80:
        return "Medium"
    return "Low"


def make_transition_soc_code(title: str, prefix: str) -> str:
    slug = re.sub(r"[^A-Z0-9]+", "", title.upper())[:6] or "ROLE"
    return f"99-{prefix}{slug}"


async def get_or_create_occupation(
    session: AsyncSession,
    title: str,
    sector: str,
    preferred_soc: str | None = None,
) -> Occupation:
    title_clean = title.strip()

    existing = await session.execute(
        select(Occupation).where(Occupation.title == title_clean)
    )
    occupation = existing.scalar_one_or_none()
    if occupation:
        return occupation

    soc_code = preferred_soc or make_transition_soc_code(title_clean, "TR")
    suffix = 1
    while True:
        existing_soc = await session.execute(
            select(Occupation).where(Occupation.soc_code == soc_code)
        )
        if not existing_soc.scalar_one_or_none():
            break
        suffix += 1
        soc_code = f"{preferred_soc or make_transition_soc_code(title_clean, 'TR')}-{suffix}"

    occupation = Occupation(soc_code=soc_code, title=title_clean, sector=sector)
    session.add(occupation)
    await session.flush()
    return occupation


def infer_sector_from_title(title: str, fallback: str = "energy") -> str:
    lower = title.lower()
    if any(token in lower for token in ["truck", "driver", "rail", "logistics", "transport", "conductor", "switchman"]):
        return "transport"
    if any(token in lower for token in ["construction", "electrician", "plumber", "welder", "equipment", "manager", "maint."]):
        return "construction"
    if any(token in lower for token in ["power", "wind", "solar", "pipeline", "refinery", "miner"]):
        return "energy"
    return fallback


async def migrate_occupations(session: AsyncSession):
    """Import occupations from ETD database."""
    print("Migrating occupations...")

    if not V1_ETD_DB.exists():
        print(f"  Warning: ETD database not found at {V1_ETD_DB}")
        # Create some default occupations for the three sectors
        default_occs = [
            # Transport
            ("53-3032.00", "Heavy and Tractor-Trailer Truck Drivers", "transport"),
            (
                "53-1047.00",
                "First-Line Supervisors of Transportation Workers",
                "transport",
            ),
            ("53-6051.00", "Transportation Inspectors", "transport"),
            (
                "11-3071.00",
                "Transportation, Storage, and Distribution Managers",
                "transport",
            ),
            # Energy
            ("47-2231.00", "Solar Photovoltaic Installers", "energy"),
            ("49-9081.00", "Wind Turbine Service Technicians", "energy"),
            ("17-2199.00", "Engineers, All Other", "energy"),
            ("51-8013.00", "Power Plant Operators", "energy"),
            # Construction
            ("47-2061.00", "Construction Laborers", "construction"),
            (
                "47-1011.00",
                "First-Line Supervisors of Construction Trades",
                "construction",
            ),
            ("17-1011.00", "Architects, Except Landscape and Naval", "construction"),
            ("11-9021.00", "Construction Managers", "construction"),
        ]
        for soc, title, sector in default_occs:
            occ = Occupation(soc_code=soc, title=title, sector=sector)
            session.add(occ)
        await session.commit()
        print(f"  Created {len(default_occs)} default occupations")
        return

    conn = sqlite3.connect(V1_ETD_DB)
    cursor = conn.cursor()

    cursor.execute("SELECT soc_code, occupation_title FROM occupations")
    rows = cursor.fetchall()

    count = 0
    for soc_code, title in rows:
        # Determine sector from SOC prefix
        prefix = soc_code[:2]
        if prefix in ["53", "49"]:
            sector = "transport"
        elif prefix in ["47", "51"]:
            sector = "construction"
        else:
            sector = "energy"

        existing = await session.execute(
            select(Occupation).where(Occupation.soc_code == soc_code)
        )
        if not existing.scalar_one_or_none():
            occ = Occupation(soc_code=soc_code, title=title, sector=sector)
            session.add(occ)
            count += 1

    await session.commit()
    conn.close()
    print(f"  Imported {count} occupations")


async def migrate_industries(session: AsyncSession):
    """Import industries from ETD database."""
    print("Migrating industries...")

    if not V1_ETD_DB.exists():
        print("  Skipping (ETD database not found)")
        return

    conn = sqlite3.connect(V1_ETD_DB)
    cursor = conn.cursor()

    cursor.execute("SELECT naics_code, industry_name, sector FROM industries")
    rows = cursor.fetchall()

    count = 0
    for naics_code, name, db_sector in rows:
        # Use sector from database, normalize it
        sector = db_sector.lower() if db_sector else "energy"

        existing = await session.execute(
            select(Industry).where(Industry.naics_code == naics_code)
        )
        if not existing.scalar_one_or_none():
            ind = Industry(naics_code=naics_code, name=name, sector=sector)
            session.add(ind)
            count += 1

    await session.commit()
    conn.close()
    print(f"  Imported {count} industries")


async def migrate_tech_trends(session: AsyncSession):
    """Import technology trends from ETD database or TypeScript."""
    print("Migrating technology trends...")

    # Try ETD database first
    if V1_ETD_DB.exists():
        conn = sqlite3.connect(V1_ETD_DB)
        cursor = conn.cursor()

        try:
            cursor.execute("SELECT name, category FROM technology_trends")
            rows = cursor.fetchall()

            count = 0
            for name, category in rows:
                existing = await session.execute(
                    select(TechnologyTrend).where(TechnologyTrend.name == name)
                )
                if not existing.scalar_one_or_none():
                    trend = TechnologyTrend(name=name, category=category)
                    session.add(trend)
                    count += 1

            await session.commit()
            conn.close()
            print(f"  Imported {count} trends from ETD database")
            return
        except sqlite3.OperationalError:
            conn.close()

    # Fallback: default trends
    default_trends = [
        ("AI/ML Applications", "AI/ML"),
        ("Automation & Robotics", "Automation"),
        ("Electric Vehicles", "Electrification"),
        ("Autonomous Systems", "Automation"),
        ("IoT & Sensors", "IoT"),
        ("Renewable Energy", "Sustainability"),
        ("Smart Grid", "Energy"),
        ("Drones/UAVs", "Automation"),
        ("Building Information Modeling", "Digital Tools"),
        ("Cybersecurity", "Security"),
    ]

    count = 0
    for name, category in default_trends:
        existing = await session.execute(
            select(TechnologyTrend).where(TechnologyTrend.name == name)
        )
        if not existing.scalar_one_or_none():
            trend = TechnologyTrend(name=name, category=category)
            session.add(trend)
            count += 1

    await session.commit()
    print(f"  Created {count} default trends")


async def migrate_emerging_tasks(session: AsyncSession):
    """Import emerging tasks from ETD database."""
    print("Migrating emerging tasks...")

    if not V1_ETD_DB.exists():
        print("  Skipping (ETD database not found)")
        return

    conn = sqlite3.connect(V1_ETD_DB)
    cursor = conn.cursor()

    # Get occupation mapping
    occ_result = await session.execute(select(Occupation))
    occ_map = {occ.soc_code: occ.id for occ in occ_result.scalars().all()}

    cursor.execute("""
        SELECT t.task_statement, t.relevance_score, t.importance_score,
               t.time_horizon, o.soc_code
        FROM emerging_tasks t
        JOIN occupations o ON t.occupation_id = o.occupation_id
    """)
    rows = cursor.fetchall()

    count = 0
    for task_stmt, relevance, importance, horizon, soc_code in rows:
        occ_id = occ_map.get(soc_code)
        if not occ_id:
            continue

        task = EmergingTask(
            occupation_id=occ_id,
            task_statement=task_stmt,
            domain_source="Imported",
            relevance_score=relevance,
            importance_score=importance,
            time_horizon=horizon,
            validated=True,  # Assume imported tasks are validated
        )
        session.add(task)
        count += 1

    await session.commit()
    conn.close()
    print(f"  Imported {count} emerging tasks")


async def migrate_certifications(session: AsyncSession):
    """Import certifications from TypeScript data."""
    print("Migrating certifications...")

    ts_file = V1_FRONTEND_DATA / "certifications.ts"
    if not ts_file.exists():
        print(f"  Warning: {ts_file} not found")
        return

    content = ts_file.read_text()
    certs = parse_typescript_array(content, "CERTIFICATIONS")

    count = 0
    updated = 0
    for cert in certs:
        name = cert.get("name") or cert.get("certification")
        if not name:
            continue

        existing = await session.execute(
            select(Certification).where(Certification.name == name)
        )
        certification = existing.scalar_one_or_none()

        payload = {
            "provider": cert.get("provider") or cert.get("organization"),
            "sector": normalize_sector(cert.get("sector"), default="all"),
            "skills_covered": cert.get("skills") or cert.get("skillsCovered"),
            "cost_estimate": parse_money_estimate(cert.get("cost")),
            "duration_hours": parse_duration_hours(cert.get("duration")),
            "cost_label": cert.get("cost"),
            "duration_label": cert.get("duration"),
            "fast_track": cert.get("fastTrack"),
            "description": cert.get("description"),
        }

        if certification:
            for key, value in payload.items():
                setattr(certification, key, value)
            updated += 1
        else:
            c = Certification(name=name, **payload)
            session.add(c)
            count += 1

    await session.commit()
    print(f"  Imported {count} certifications ({updated} updated)")


async def migrate_transitions(session: AsyncSession):
    """Import workforce transition pathways from TypeScript data."""
    print("Migrating workforce transitions...")

    ts_file = V1_FRONTEND_DATA / "certifications.ts"
    if not ts_file.exists():
        print(f"  Warning: {ts_file} not found")
        return

    content = ts_file.read_text()
    transitions = parse_typescript_array(content, "WORKFORCE_TRANSITIONS")

    count = 0
    updated = 0
    for row in transitions:
        from_title = row.get("from")
        to_title = row.get("to")
        archetype = row.get("from")
        if not from_title or not to_title or not archetype:
            continue

        from_sector = infer_sector_from_title(from_title)
        to_sector = infer_sector_from_title(to_title, fallback=from_sector)
        from_occ = await get_or_create_occupation(
            session,
            from_title,
            from_sector,
            preferred_soc=make_transition_soc_code(from_title, "FR"),
        )
        to_occ = await get_or_create_occupation(
            session,
            to_title,
            to_sector,
            preferred_soc=make_transition_soc_code(to_title, "TO"),
        )

        existing = await session.execute(
            select(WorkforceTransition).where(
                WorkforceTransition.archetype == archetype,
                WorkforceTransition.from_occupation_id == from_occ.id,
                WorkforceTransition.to_occupation_id == to_occ.id,
            )
        )
        transition = existing.scalar_one_or_none()

        fit_pct = row.get("fitPct")
        certs_needed = row.get("certsNeeded")
        time_months = parse_duration_months(row.get("timeline"))
        payload = {
            "fit_pct": fit_pct,
            "certs_needed": certs_needed,
            "certs_held": row.get("certsHeld"),
            "certs_required": row.get("certsRequired"),
            "skills_to_learn": row.get("mustLearn"),
            "skills_to_unlearn": row.get("mustUnlearn"),
            "time_months": time_months,
            "timeline_label": row.get("timeline"),
            "cost_estimate": parse_money_estimate(row.get("cost")),
            "cost_label": row.get("cost"),
            "fast_track": row.get("fastTrack"),
            "difficulty": infer_difficulty(time_months, certs_needed, fit_pct),
        }

        if transition:
            for key, value in payload.items():
                setattr(transition, key, value)
            updated += 1
        else:
            transition = WorkforceTransition(
                archetype=archetype,
                from_occupation_id=from_occ.id,
                to_occupation_id=to_occ.id,
                **payload,
            )
            session.add(transition)
            count += 1

    await session.commit()
    print(f"  Imported {count} transitions ({updated} updated)")


async def migrate_france_macro(session: AsyncSession):
    """Import France macro decomposition from CSV files."""
    print("Migrating France macro decomposition...")

    sectors = ["Energy", "Transport", "Construction"]
    total_count = 0

    for sector in sectors:
        csv_file = V1_CSV_DIR / f"FR_{sector}_Macro_Decomp.csv"
        if not csv_file.exists():
            print(f"  Warning: {csv_file} not found")
            continue

        with open(csv_file, "r") as f:
            reader = csv.DictReader(f)
            count = 0

            for row in reader:
                # Map column names (may vary)
                subsector = (
                    row.get("Subsector")
                    or row.get("Sub-Sector")
                    or row.get("subsector", "")
                )
                scale = float(
                    row.get("ScaleEffect")
                    or row.get("Scale Effect")
                    or row.get("scale_effect", 0)
                )
                mix = float(
                    row.get("MixEffect")
                    or row.get("Mix Effect")
                    or row.get("mix_effect", 0)
                )
                total = float(
                    row.get("TotalChange")
                    or row.get("Total Change")
                    or row.get("total_change", 0)
                )
                contrib = (
                    row.get("ContributionPct")
                    or row.get("Contribution Pct")
                    or row.get("contribution_pct")
                )
                contrib = float(contrib) if contrib else None

                macro = FranceMacroDecomp(
                    sector=sector.lower(),
                    subsector=subsector,
                    scale_effect=scale,
                    mix_effect=mix,
                    total_change=total,
                    contribution_pct=contrib,
                )
                session.add(macro)
                count += 1

            total_count += count

    await session.commit()
    print(f"  Imported {total_count} France macro rows")


async def run_migration():
    """Run the full migration."""
    print("=" * 60)
    print("Dynamic PowerTechsOS Data Migration")
    print("=" * 60)
    print(f"\nSource: {PROJECT_ROOT}")
    print(f"Target: {settings.database_url}\n")

    # Create engine and session
    engine = create_async_engine(settings.database_url, echo=False)
    async_session = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        await migrate_occupations(session)
        await migrate_industries(session)
        await migrate_tech_trends(session)
        await migrate_emerging_tasks(session)
        await migrate_certifications(session)
        await migrate_transitions(session)
        await migrate_france_macro(session)

    await engine.dispose()

    print("\n" + "=" * 60)
    print("Migration complete!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_migration())
