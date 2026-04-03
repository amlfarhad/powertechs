"""
Policy caveat overlay computation.
Compares California skill growth projections against France macro decomposition
to identify policy-sensitive vs. robust growth/decline patterns.

Ported from powertechs_autopilot/apply_policy_caveat_overlay.py
"""

from typing import List, Dict, Optional
from collections import defaultdict
import re


# Caveat flag definitions
CAVEAT_FLAGS = {
    "robust_growth": "Robust Growth",
    "robust_decline": "Robust Decline",
    "policy_sensitive_growth": "Policy-Sensitive Growth",
    "policy_sensitive_decline": "Policy-Sensitive Decline",
    "mixed": "Mixed/Flat",
}


def get_direction(value: float, threshold: float = 0.5) -> str:
    """Determine direction from a numeric value."""
    if value > threshold:
        return "growth"
    elif value < -threshold:
        return "decline"
    return "flat"


def compute_caveat_flag(ca_direction: str, fr_direction: str) -> str:
    """
    Determine caveat flag based on CA and France directions.

    | CA Direction | FR Direction | Caveat Flag              |
    |--------------|--------------|--------------------------|
    | Growth       | Growth       | Robust Growth            |
    | Decline      | Decline      | Robust Decline           |
    | Growth       | Decline      | Policy-Sensitive Growth  |
    | Decline      | Growth       | Policy-Sensitive Decline |
    | Mixed/Flat   | *            | Mixed/Flat               |
    """
    if ca_direction == "flat" or fr_direction == "flat":
        return CAVEAT_FLAGS["mixed"]

    if ca_direction == "growth" and fr_direction == "growth":
        return CAVEAT_FLAGS["robust_growth"]
    elif ca_direction == "decline" and fr_direction == "decline":
        return CAVEAT_FLAGS["robust_decline"]
    elif ca_direction == "growth" and fr_direction == "decline":
        return CAVEAT_FLAGS["policy_sensitive_growth"]
    elif ca_direction == "decline" and fr_direction == "growth":
        return CAVEAT_FLAGS["policy_sensitive_decline"]

    return CAVEAT_FLAGS["mixed"]


def match_skill_to_macro(
    skill_name: str, france_subsectors: List[dict]
) -> Optional[dict]:
    """
    Match a skill name to the most relevant France macro subsector.
    Maps technology-focused emerging skills to generic O*NET skill categories.
    """
    skill_lower = skill_name.lower()

    # Define mapping from skill patterns to France subsector categories
    # France subsectors are O*NET-style: "working with computers", "information skills", etc.
    skill_to_subsector_map = {
        # Computer/IT/Software skills → "working with computers"
        "working with computers": [
            "ai",
            "ml",
            "machine learning",
            "artificial intelligence",
            "software",
            "computer",
            "digital",
            "code",
            "programming",
            "algorithm",
            "data",
            "analytics",
            "cybersecurity",
            "network",
            "iot",
            "sensor",
            "edge",
            "cloud",
            "database",
            "system",
        ],
        # Information/analysis skills → "information skills"
        "information skills": [
            "information",
            "analyze",
            "analysis",
            "monitoring",
            "predictive",
            "strategies",
            "assessment",
            "evaluation",
            "insight",
            "reporting",
            "documentation",
            "research",
            "intelligence",
        ],
        # Communication/collaboration → "communication, collaboration and creativity"
        "communication, collaboration and creativity": [
            "communication",
            "collaboration",
            "creativity",
            "design",
            "user",
            "customer",
            "interface",
            "experience",
            "presentation",
            "training",
            "education",
            "coordination",
        ],
        # Management skills → "management skills"
        "management skills": [
            "management",
            "manage",
            "planning",
            "project",
            "resource",
            "budget",
            "leadership",
            "supervision",
            "compliance",
            "regulatory",
            "policy",
            "governance",
            "risk",
        ],
        # Physical/technical work → "working with machinery and specialised equipment"
        "working with machinery and specialised equipment": [
            "machinery",
            "equipment",
            "installation",
            "repair",
            "maintenance",
            "manufacturing",
            "assembly",
            "fabrication",
            "tool",
            "autonomous",
            "robot",
            "drone",
            "vehicle",
            "turbine",
            "solar",
            "wind",
            "battery",
            "storage",
            "grid",
            "electric",
            "charging",
            "hydrogen",
        ],
        # Construction/building → "constructing"
        "constructing": [
            "construction",
            "building",
            "bim",
            "prefab",
            "structural",
            "architecture",
            "engineering",
            "infrastructure",
            "facility",
        ],
        # Logistics/material handling → "handling and moving"
        "handling and moving": [
            "handling",
            "moving",
            "logistics",
            "supply",
            "chain",
            "inventory",
            "warehouse",
            "distribution",
            "delivery",
            "transportation",
            "fleet",
        ],
        # Healthcare/assistance → "assisting and caring"
        "assisting and caring": [
            "assisting",
            "caring",
            "patient",
            "health",
            "medical",
            "telehealth",
            "healthcare",
            "clinical",
            "therapy",
            "support",
            "assistance",
        ],
    }

    # Find best matching subsector
    best_match = None
    best_score = 0

    for subsector in france_subsectors:
        subsector_name = subsector.get("subsector", "").lower()

        # Check if this subsector is in our mapping
        if subsector_name in skill_to_subsector_map:
            keywords = skill_to_subsector_map[subsector_name]

            # Count keyword matches
            score = sum(1 for kw in keywords if kw in skill_lower)

            if score > best_score:
                best_score = score
                best_match = subsector

    # Return match if we found at least one keyword overlap
    return best_match if best_score >= 1 else None


def compute_policy_overlay(skill_growth: List[dict], france_data: List[dict]) -> dict:
    """
    Compute policy caveat overlay by comparing CA skill growth
    against France macro decomposition.

    Args:
        skill_growth: List of skill growth dicts with ca_scaled_growth_pct
        france_data: List of France macro decomposition dicts

    Returns:
        Dict with skills and summary
    """
    results = []
    summary = defaultdict(int)

    for skill in skill_growth:
        skill_name = skill["skill_name"]
        ca_growth = skill["ca_scaled_growth_pct"]
        ca_direction = get_direction(ca_growth)

        # Try to match to France data
        fr_match = match_skill_to_macro(skill_name, france_data)

        if fr_match:
            fr_contribution = fr_match.get("contribution_pct") or fr_match.get(
                "total_change", 0
            )
            fr_direction = get_direction(fr_contribution)
            macro_skill = fr_match.get("subsector")
        else:
            fr_contribution = None
            fr_direction = "unknown"
            macro_skill = None

        # Determine caveat flag
        if fr_direction == "unknown":
            caveat_flag = CAVEAT_FLAGS["mixed"]
        else:
            caveat_flag = compute_caveat_flag(ca_direction, fr_direction)

        summary[caveat_flag] += 1

        results.append(
            {
                "skill_name": skill_name,
                "ca_growth_pct": ca_growth,
                "ca_direction": ca_direction,
                "fr_contribution_pct": fr_contribution,
                "fr_direction": fr_direction if fr_direction != "unknown" else None,
                "caveat_flag": caveat_flag,
                "macro_skill": macro_skill,
            }
        )

    return {"skills": results, "summary": dict(summary)}
