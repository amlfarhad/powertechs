"""
LQ-scaled growth forecasting.
Ported from powertechs_autopilot/forecasting_agent.py

Formulas:
- LQ = (CA_Emp / Total_CA_Emp) / (Natl_Emp / Total_Natl_Emp)
- Natl_Growth_Pct = Projected_Openings / Natl_Emp
- CA_Scaled_Growth_Pct = Natl_Growth_Pct * LQ
- Weighted_Skill_Growth = SUM(Importance * Growth) / SUM(Importance)
"""

from typing import List, Dict, Optional
from collections import defaultdict


def compute_lq(
    ca_employment: int, national_employment: int, total_ca: int, total_national: int
) -> float:
    """
    Compute Location Quotient for an occupation.

    LQ > 1: California has higher concentration than national average
    LQ < 1: California has lower concentration than national average
    """
    if total_ca == 0 or total_national == 0 or national_employment == 0:
        return 1.0

    ca_share = ca_employment / total_ca
    national_share = national_employment / total_national

    if national_share == 0:
        return 1.0

    return ca_share / national_share


def compute_national_growth(projected_openings: int, national_employment: int) -> float:
    """Compute national growth percentage from projected openings."""
    if national_employment == 0:
        return 0.0
    return (projected_openings / national_employment) * 100


def compute_ca_scaled_growth(
    national_growth_pct: float, lq: float, direction_multiplier: float = 1.0
) -> float:
    """
    Compute California-scaled growth percentage.

    Args:
        national_growth_pct: National growth percentage
        lq: Location Quotient
        direction_multiplier: +1 for growth skills, -1 for declining skills
    """
    return national_growth_pct * lq * direction_multiplier


def compute_lq_growth(
    tasks_data: List[dict], employment_data: Dict[str, dict]
) -> List[dict]:
    """
    Compute LQ-scaled growth for occupations.

    Args:
        tasks_data: List of task dicts with soc_code, importance_score
        employment_data: Dict mapping soc_code to employment data

    Returns:
        List of occupation growth projections
    """
    # Compute totals for LQ calculation
    total_ca = sum(emp.get("ca_employment", 0) for emp in employment_data.values())
    total_national = sum(
        emp.get("national_employment", 0) for emp in employment_data.values()
    )

    results = []
    processed_socs = set()

    for task in tasks_data:
        soc_code = task["soc_code"]

        if soc_code in processed_socs:
            continue
        processed_socs.add(soc_code)

        emp = employment_data.get(soc_code, {})
        ca_emp = emp.get("ca_employment", 0)
        natl_emp = emp.get("national_employment", 0)
        proj_openings = emp.get("projected_openings", 0)

        # Compute LQ
        lq = emp.get("lq") or compute_lq(ca_emp, natl_emp, total_ca, total_national)

        # Compute growth
        natl_growth = compute_national_growth(proj_openings, natl_emp)
        ca_growth = compute_ca_scaled_growth(natl_growth, lq)

        results.append(
            {
                "soc_code": soc_code,
                "occupation_title": task.get("occupation_title", soc_code),
                "ca_employment": ca_emp,
                "national_employment": natl_emp,
                "lq": round(lq, 3),
                "national_growth_pct": round(natl_growth, 2),
                "ca_scaled_growth_pct": round(ca_growth, 2),
                "direction": "growth"
                if ca_growth > 0
                else "decline"
                if ca_growth < 0
                else "flat",
            }
        )

    return results


def compute_skill_aggregates(
    tasks_data: List[dict], employment_data: Dict[str, dict]
) -> List[dict]:
    """
    Compute weighted skill growth aggregates.

    Formula:
    Skill_Growth = SUM(Importance_i * CA_Growth_i) / SUM(Importance_i)
    for all tasks i that belong to the skill cluster.

    Args:
        tasks_data: List of task dicts with cluster_id, clustered_skill_name, importance_score
        employment_data: Dict mapping soc_code to employment data

    Returns:
        List of skill growth projections
    """
    # First compute occupation-level growth
    occ_growth = {}
    total_ca = sum(emp.get("ca_employment", 0) for emp in employment_data.values())
    total_national = sum(
        emp.get("national_employment", 0) for emp in employment_data.values()
    )

    for task in tasks_data:
        soc_code = task["soc_code"]
        if soc_code in occ_growth:
            continue

        emp = employment_data.get(soc_code, {})
        ca_emp = emp.get("ca_employment", 0)
        natl_emp = emp.get("national_employment", 0)
        proj_openings = emp.get("projected_openings", 0)

        lq = emp.get("lq") or compute_lq(ca_emp, natl_emp, total_ca, total_national)
        natl_growth = compute_national_growth(proj_openings, natl_emp)
        ca_growth = compute_ca_scaled_growth(natl_growth, lq)

        occ_growth[soc_code] = {"ca_growth": ca_growth, "lq": lq}

    # Aggregate by skill cluster
    skill_data = defaultdict(
        lambda: {
            "weighted_sum": 0.0,
            "importance_sum": 0.0,
            "lq_sum": 0.0,
            "occupations": set(),
            "task_count": 0,
        }
    )

    for task in tasks_data:
        skill_name = task.get(
            "clustered_skill_name", f"Cluster {task.get('cluster_id', 0)}"
        )
        soc_code = task["soc_code"]
        importance = task.get("importance_score", 3.0)

        growth_info = occ_growth.get(soc_code, {"ca_growth": 0, "lq": 1.0})

        skill_data[skill_name]["weighted_sum"] += importance * growth_info["ca_growth"]
        skill_data[skill_name]["importance_sum"] += importance
        skill_data[skill_name]["lq_sum"] += growth_info["lq"]
        skill_data[skill_name]["occupations"].add(
            task.get("occupation_title", soc_code)
        )
        skill_data[skill_name]["task_count"] += 1

    # Compute final aggregates
    results = []
    for skill_name, data in skill_data.items():
        if data["importance_sum"] > 0:
            weighted_growth = data["weighted_sum"] / data["importance_sum"]
            avg_lq = data["lq_sum"] / data["task_count"]
        else:
            weighted_growth = 0
            avg_lq = 1.0

        results.append(
            {
                "skill_name": skill_name,
                "ca_scaled_growth_pct": round(weighted_growth, 2),
                "lq": round(avg_lq, 3),
                "direction": "growth"
                if weighted_growth > 0
                else "decline"
                if weighted_growth < 0
                else "flat",
                "contributing_occupations": sorted(data["occupations"]),
                "task_count": data["task_count"],
            }
        )

    # Sort by growth descending
    results.sort(key=lambda x: x["ca_scaled_growth_pct"], reverse=True)

    return results
