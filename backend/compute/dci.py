"""
Direction Consistency Index (DCI) computation.

Formula:
DCI = (PositiveSignalMass - NegativeSignalMass) / (PositiveSignalMass + NegativeSignalMass) * 100

Where:
- PositiveSignalMass = RobustGrowth + PolicySensitiveGrowth (weighted share)
- NegativeSignalMass = RobustDecline + PolicySensitiveDecline (weighted share)

DCI ranges from -100 (all decline) to +100 (all growth)
"""

from typing import List, Dict


def compute_dci(policy_results: Dict[str, dict]) -> List[dict]:
    """
    Compute Direction Consistency Index for each sector.

    Args:
        policy_results: Dict mapping sector to policy overlay results

    Returns:
        List of DCI results per sector
    """
    results = []

    for sector in ["construction", "energy", "transport"]:
        data = policy_results.get(sector, {"summary": {}})
        summary = data.get("summary", {})

        # Count by caveat type
        robust_growth = summary.get("Robust Growth", 0)
        robust_decline = summary.get("Robust Decline", 0)
        policy_growth = summary.get("Policy-Sensitive Growth", 0)
        policy_decline = summary.get("Policy-Sensitive Decline", 0)
        mixed = summary.get("Mixed/Flat", 0)

        total = robust_growth + robust_decline + policy_growth + policy_decline + mixed

        if total == 0:
            results.append(
                {
                    "sector": sector,
                    "positive_signal_mass": 0,
                    "negative_signal_mass": 0,
                    "dci": 0,
                    "interpretation": "No Data",
                }
            )
            continue

        # Compute weighted shares (as percentages)
        positive_signal_mass = ((robust_growth + policy_growth) / total) * 100
        negative_signal_mass = ((robust_decline + policy_decline) / total) * 100

        # Compute DCI
        total_signal = positive_signal_mass + negative_signal_mass
        if total_signal > 0:
            dci = ((positive_signal_mass - negative_signal_mass) / total_signal) * 100
        else:
            dci = 0

        # Interpretation
        if dci > 20:
            interpretation = "Net Growth"
        elif dci < -20:
            interpretation = "Net Decline"
        else:
            interpretation = "Mixed"

        results.append(
            {
                "sector": sector,
                "positive_signal_mass": round(positive_signal_mass, 2),
                "negative_signal_mass": round(negative_signal_mass, 2),
                "dci": round(dci, 2),
                "interpretation": interpretation,
            }
        )

    return results


def compute_overall_dci(sector_dcis: List[dict]) -> dict:
    """
    Compute overall DCI across all sectors.

    Args:
        sector_dcis: List of sector DCI results

    Returns:
        Overall DCI dict
    """
    if not sector_dcis:
        return {
            "positive_signal_mass": 0,
            "negative_signal_mass": 0,
            "dci": 0,
            "interpretation": "No Data",
        }

    total_positive = sum(s["positive_signal_mass"] for s in sector_dcis)
    total_negative = sum(s["negative_signal_mass"] for s in sector_dcis)

    n = len(sector_dcis)
    avg_positive = total_positive / n
    avg_negative = total_negative / n

    total_signal = avg_positive + avg_negative
    if total_signal > 0:
        overall_dci = ((avg_positive - avg_negative) / total_signal) * 100
    else:
        overall_dci = 0

    if overall_dci > 20:
        interpretation = "Net Growth"
    elif overall_dci < -20:
        interpretation = "Net Decline"
    else:
        interpretation = "Mixed"

    return {
        "positive_signal_mass": round(avg_positive, 2),
        "negative_signal_mass": round(avg_negative, 2),
        "dci": round(overall_dci, 2),
        "interpretation": interpretation,
    }
