"""
Import external BLS and France macro data into PostgreSQL.

This script is intended to load files from the mounted /import_data directory:
- OES_Report_CA_cleaned.csv (California employment by SOC code)
- OES_Report_cleaned.csv (National employment by SOC code)
- job_growth_rate.csv (projected openings by SOC code)
- FR_Construction_Macro_Decomp.csv
- FR_Energy_Macro_Decomp.csv
- FR_Transport_Macro_Decomp.csv
- policy_caveat_overlay_all_sectors.csv
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path
from difflib import SequenceMatcher, get_close_matches

from sqlalchemy import create_engine, select, delete
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).parent.parent))

from db.models import Occupation, EmploymentData, FranceMacroDecomp, PolicyCaveatOverlay
from config import get_settings


IMPORT_DIR = Path("/import_data")


def to_float(value: str | None) -> float | None:
    if value is None:
        return None
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def load_projection_openings_from_file(file_path: Path) -> dict[str, float]:
    """Load projected openings from either CSV growth file or XLSX industry files."""
    projected_openings: dict[str, float] = {}

    if not file_path.exists():
        return projected_openings

    if file_path.suffix.lower() == ".csv":
        with file_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if "norm_code" in (reader.fieldnames or []):
                aggregates: dict[str, dict[str, float]] = {}
                for row in reader:
                    soc = (row.get("norm_code") or "").strip().split(".")[0]
                    emp_2024 = to_float(row.get("Employment_2024"))
                    emp_2034 = to_float(row.get("Employment_2034"))
                    if soc and emp_2024 is not None and emp_2034 is not None:
                        if soc not in aggregates:
                            aggregates[soc] = {
                                "sum_2024": 0.0,
                                "sum_2034": 0.0,
                                "count": 0.0,
                            }
                        aggregates[soc]["sum_2024"] += emp_2024
                        aggregates[soc]["sum_2034"] += emp_2034
                        aggregates[soc]["count"] += 1.0

                for soc, agg in aggregates.items():
                    count = agg["count"] or 1.0
                    projected_openings[soc] = (
                        agg["sum_2034"] - agg["sum_2024"]
                    ) / count
                return projected_openings

            if "Code" in (
                reader.fieldnames or []
            ) and "Projected Job Openings (2024-2034)" in (reader.fieldnames or []):
                for row in reader:
                    soc = (row.get("Code") or "").strip().split(".")[0]
                    opens = to_float(row.get("Projected Job Openings (2024-2034)"))
                    if soc and opens is not None:
                        projected_openings[soc] = opens
                return projected_openings

        return projected_openings

    if file_path.suffix.lower() in {".xlsx", ".xls"}:
        import pandas as pd

        raw = pd.read_excel(file_path, sheet_name=0, header=None)
        header_idx = None
        for i, row in raw.iterrows():
            vals = [str(v).strip() for v in row.values]
            if (
                "Code" in vals
                and "Occupation" in vals
                and any("Projected Job Openings" in v for v in vals)
            ):
                header_idx = i
                break

        if header_idx is None:
            return projected_openings

        cols = [
            str(v).strip() if str(v).strip().lower() != "nan" else f"col_{j}"
            for j, v in enumerate(raw.iloc[header_idx].values)
        ]
        df = raw.iloc[header_idx + 1 :].copy()
        df.columns = cols
        if (
            "Code" not in df.columns
            or "Projected Job Openings (2024-2034)" not in df.columns
        ):
            return projected_openings

        for _, row in df.iterrows():
            soc = str(row.get("Code", "")).strip().split(".")[0]
            opens = to_float(row.get("Projected Job Openings (2024-2034)"))
            if soc and opens is not None:
                projected_openings[soc] = opens

    return projected_openings


def import_france_macro(session: Session) -> int:
    sector_files = {
        "construction": IMPORT_DIR / "FR_Construction_Macro_Decomp.csv",
        "energy": IMPORT_DIR / "FR_Energy_Macro_Decomp.csv",
        "transport": IMPORT_DIR / "FR_Transport_Macro_Decomp.csv",
    }

    session.execute(delete(FranceMacroDecomp))
    inserted = 0

    for sector, file_path in sector_files.items():
        if not file_path.exists():
            print(f"Missing file: {file_path}")
            continue

        with file_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                subsector = (
                    row.get("Macro_Skill")
                    or row.get("Subsector")
                    or row.get("subsector")
                    or "Unknown"
                ).strip()

                scale_effect = to_float(
                    row.get("ScaleEffect") or row.get("scale_effect")
                )
                mix_effect = to_float(row.get("MixEffect") or row.get("mix_effect"))
                total_change = to_float(
                    row.get("TotalChange") or row.get("total_change")
                )
                contribution_pct = to_float(
                    row.get("ContributionPct")
                    or row.get("contribution_pct")
                    or row.get("w35")
                )

                session.add(
                    FranceMacroDecomp(
                        sector=sector,
                        subsector=subsector,
                        scale_effect=scale_effect,
                        mix_effect=mix_effect,
                        total_change=total_change,
                        contribution_pct=contribution_pct,
                    )
                )
                inserted += 1

    session.commit()
    return inserted


def import_employment(session: Session) -> int:
    """
    Import real OES employment data from CA and National files.
    Calculate LQ = (CA_Emp / Total_CA_Emp) / (Natl_Emp / Total_Natl_Emp)
    Use job_growth_rate.csv for projected openings.
    """
    ca_file = IMPORT_DIR / "OES_Report_CA_cleaned.csv"
    national_file = IMPORT_DIR / "OES_Report_cleaned.csv"
    growth_file_ca = IMPORT_DIR / "job_growth_rate_CA.csv"
    growth_file = IMPORT_DIR / "job_growth_rate.csv"
    construction_file = IMPORT_DIR / "Construction.csv"
    utilities_file = IMPORT_DIR / "Utilities.xlsx"
    transport_file = IMPORT_DIR / "Transportation_and_Warehousing.xlsx"

    if not ca_file.exists():
        print(f"Missing file: {ca_file}")
        return 0
    if not national_file.exists():
        print(f"Missing file: {national_file}")
        return 0

    occupations = session.execute(select(Occupation)).scalars().all()
    occ_by_soc = {o.soc_code.split(".")[0]: o for o in occupations}

    # Load CA employment data
    ca_employment = {}
    ca_titles: dict[str, str] = {}
    total_ca_emp = None
    with ca_file.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            soc = (row.get("occ_code") or "").strip()
            emp = to_float(row.get("Denominator_CA_Employment"))
            if soc and emp is not None:
                title = (row.get("Occupation") or "").strip()
                ca_employment[soc] = emp
                ca_titles[soc] = title
                if soc == "00-0000":
                    total_ca_emp = emp

    # Load National employment data
    national_employment = {}
    national_titles: dict[str, str] = {}
    total_national_emp = None
    with national_file.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            soc = (row.get("occ_code") or "").strip()
            emp = to_float(row.get("Employment (1)"))
            if soc and emp is not None:
                title = (row.get("Occupation") or "").strip()
                national_employment[soc] = emp
                national_titles[soc] = title
                if soc == "00-0000":
                    total_national_emp = emp

    # Fallback totals if 00-0000 is missing
    if total_ca_emp is None:
        total_ca_emp = sum(
            v for k, v in ca_employment.items() if k != "00-0000" and k[-2:] != "00"
        )
    if total_national_emp is None:
        total_national_emp = sum(
            v
            for k, v in national_employment.items()
            if k != "00-0000" and k[-2:] != "00"
        )

    # Load projected openings from all available authoritative files.
    # Later files override earlier files for the same SOC.
    projected_openings: dict[str, float] = {}
    projection_sources = [
        growth_file,
        growth_file_ca,
        construction_file,
        utilities_file,
        transport_file,
    ]
    for source in projection_sources:
        source_data = load_projection_openings_from_file(source)
        if source_data:
            projected_openings.update(source_data)
            print(
                f"Loaded projected openings from {source.name}: {len(source_data)} SOCs"
            )

    # ---------------------------------------------------------------------
    # Occupation crosswalk: map custom/non-standard SOC occupations to
    # canonical SOC using deterministic title matching.
    # ---------------------------------------------------------------------
    def normalize_title(text: str) -> str:
        text = text.lower().replace("&", " and ")
        text = re.sub(r"\(.*?\)", " ", text)
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    canon_soc_set = set(ca_employment.keys()) & set(national_employment.keys())
    canon_soc_set.discard("00-0000")

    title_to_soc: dict[str, list[str]] = {}
    for soc in canon_soc_set:
        title = ca_titles.get(soc) or national_titles.get(soc) or ""
        norm = normalize_title(title)
        if not norm:
            continue
        title_to_soc.setdefault(norm, []).append(soc)

    known_norm_titles = list(title_to_soc.keys())

    def best_soc_for_title(raw_title: str) -> tuple[str | None, str, float]:
        """
        Returns (soc, method, confidence)
        """
        # Try multiple variants from slash-separated composite titles
        variants = [raw_title]
        for part in re.split(r"/|,", raw_title):
            part = part.strip()
            if part:
                variants.append(part)

        best_soc = None
        best_method = "unmapped"
        best_score = 0.0

        for v in variants:
            norm_v = normalize_title(v)
            if not norm_v:
                continue

            # Exact normalized title match
            if norm_v in title_to_soc:
                return title_to_soc[norm_v][0], "title_exact", 1.0

            # Fuzzy candidate
            near = get_close_matches(norm_v, known_norm_titles, n=1, cutoff=0.74)
            if near:
                cand_norm = near[0]
                score = SequenceMatcher(None, norm_v, cand_norm).ratio()
                if score > best_score:
                    best_score = score
                    best_soc = title_to_soc[cand_norm][0]
                    best_method = "title_fuzzy"

        if best_soc and best_score >= 0.82:
            return best_soc, best_method, best_score
        return None, "unmapped", best_score

    print(f"Total CA Employment: {total_ca_emp:,.0f}")
    print(f"Total National Employment: {total_national_emp:,.0f}")

    # Replace existing rows for year 2024 to keep the import idempotent.
    session.execute(delete(EmploymentData).where(EmploymentData.year == 2024))

    inserted = 0
    direct_mapped = 0
    crosswalk_mapped = 0
    unmapped = 0
    mapping_report: list[dict[str, str | float]] = []

    for occ in occupations:
        occ_soc = occ.soc_code.split(".")[0]
        mapped_soc = occ_soc if occ_soc in canon_soc_set else None
        method = "direct_soc" if mapped_soc else "unmapped"
        confidence = 1.0 if mapped_soc else 0.0

        if not mapped_soc:
            mapped_soc, method, confidence = best_soc_for_title(occ.title or "")

        if not mapped_soc:
            unmapped += 1
            mapping_report.append(
                {
                    "occupation_soc": occ_soc,
                    "occupation_title": occ.title,
                    "mapped_soc": "",
                    "mapped_title": "",
                    "method": "unmapped",
                    "confidence": round(confidence, 3),
                }
            )
            continue

        if method == "direct_soc":
            direct_mapped += 1
        else:
            crosswalk_mapped += 1

        ca_emp = ca_employment.get(mapped_soc, 0)
        natl_emp = national_employment.get(mapped_soc, 0)

        # Calculate LQ
        if total_ca_emp > 0 and total_national_emp > 0 and natl_emp > 0:
            lq = (ca_emp / total_ca_emp) / (natl_emp / total_national_emp)
        else:
            lq = 1.0

        # Get projected openings or default to 0
        openings = projected_openings.get(mapped_soc, 0)

        session.add(
            EmploymentData(
                occupation_id=occ.id,
                year=2024,
                ca_employment=int(round(ca_emp)),
                national_employment=int(round(natl_emp)),
                projected_openings=int(round(openings)),
                lq=lq,
            )
        )
        mapping_report.append(
            {
                "occupation_soc": occ_soc,
                "occupation_title": occ.title,
                "mapped_soc": mapped_soc,
                "mapped_title": ca_titles.get(
                    mapped_soc, national_titles.get(mapped_soc, "")
                ),
                "method": method,
                "confidence": round(confidence, 3),
            }
        )
        inserted += 1

    session.commit()

    # Persist mapping audit report for traceability.
    report_path = Path("/tmp/occupation_soc_mapping_report.csv")
    with report_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "occupation_soc",
                "occupation_title",
                "mapped_soc",
                "mapped_title",
                "method",
                "confidence",
            ],
        )
        writer.writeheader()
        writer.writerows(mapping_report)

    print(
        "Employment mapping stats: "
        f"direct={direct_mapped}, crosswalk={crosswalk_mapped}, unmapped={unmapped}"
    )
    print(f"Wrote mapping report: {report_path}")
    return inserted


def import_policy_caveat_overlay(session: Session) -> int:
    """Import pre-computed policy caveat overlay data."""
    overlay_file = IMPORT_DIR / "policy_caveat_overlay_all_sectors.csv"
    if not overlay_file.exists():
        print(f"Missing file: {overlay_file}")
        return 0

    # Clear existing data
    session.execute(delete(PolicyCaveatOverlay))
    inserted = 0

    # Sector name normalization
    sector_map = {
        "Transportation": "transport",
        "Energy": "energy",
        "Construction": "construction",
    }

    with overlay_file.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            skill_name = row.get("Analyzed Skill Name", "").strip()
            sector_raw = row.get("Sector", "").strip()
            sector = sector_map.get(sector_raw, sector_raw.lower())

            if not skill_name or not sector:
                continue

            ca_growth_pct = to_float(row.get("Weighted Average Growth Pct"))
            if ca_growth_pct is None:
                continue

            ca_direction = row.get("CA_Direction", "Flat").strip()
            fr_direction = row.get("FR_Direction", "").strip() or None
            caveat_flag = row.get("CaveatFlag", "Mixed/Flat").strip()

            mapped_macro_skill = row.get("MappedMacro_Skill", "").strip() or None
            fr_contribution_pct = to_float(row.get("FR_ContributionPct"))
            mapping_status = row.get("MappingStatus", "").strip() or None
            mapping_confidence = to_float(row.get("MappingConfidence"))

            session.add(
                PolicyCaveatOverlay(
                    sector=sector,
                    skill_name=skill_name,
                    ca_growth_pct=ca_growth_pct,
                    ca_direction=ca_direction,
                    mapped_macro_skill=mapped_macro_skill,
                    fr_contribution_pct=fr_contribution_pct,
                    fr_direction=fr_direction,
                    caveat_flag=caveat_flag,
                    mapping_status=mapping_status,
                    mapping_confidence=mapping_confidence,
                )
            )
            inserted += 1

    session.commit()
    return inserted


def main() -> None:
    settings = get_settings()
    sync_url = settings.database_url.replace("+asyncpg", "+psycopg2")
    engine = create_engine(sync_url)

    with Session(engine) as session:
        france_rows = import_france_macro(session)
        employment_rows = import_employment(session)
        policy_caveat_rows = import_policy_caveat_overlay(session)

    print(f"Imported France macro rows: {france_rows}")
    print(f"Imported employment rows: {employment_rows}")
    print(f"Imported policy caveat overlay rows: {policy_caveat_rows}")


if __name__ == "__main__":
    main()
