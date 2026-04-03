"""
Task bridge builder.
Connects emerging tasks to clustered skills for visualization.
"""

from typing import List, Dict
from collections import Counter


def build_task_bridges(
    tasks_data: List[dict],
    cluster_keywords: Dict[int, List[str]],
    skill_names: Dict[int, str],
) -> dict:
    """
    Build task-to-skill bridges for a sector.

    Args:
        tasks_data: List of task dicts with cluster assignments
        cluster_keywords: Keywords per cluster
        skill_names: Skill names per cluster

    Returns:
        Dict with bridges and cluster summary
    """
    bridges = []
    cluster_counts = Counter()

    for task in tasks_data:
        cluster_id = task.get("cluster_id", 0)
        cluster_counts[cluster_id] += 1

        bridges.append(
            {
                "task_id": task["id"],
                "task_statement": task["task_statement"],
                "soc_code": task["soc_code"],
                "occupation_title": task.get("occupation_title", ""),
                "domain_source": task.get("domain_source", ""),
                "cluster_id": cluster_id,
                "clustered_skill_name": task.get(
                    "clustered_skill_name",
                    skill_names.get(cluster_id, f"Cluster {cluster_id}"),
                ),
                "source_kind": "current",
                "source_label": None,
            }
        )

    cluster_summary = []
    for cluster_id in sorted(cluster_counts.keys()):
        cluster_summary.append(
            {
                "cluster_id": cluster_id,
                "skill_name": skill_names.get(cluster_id, f"Cluster {cluster_id}"),
                "task_count": cluster_counts[cluster_id],
                "top_keywords": cluster_keywords.get(cluster_id, []),
                "source_kind": "current",
                "source_label": None,
                "current_task_count": cluster_counts[cluster_id],
                "etd_task_count": 0,
            }
        )

    return {"bridges": bridges, "cluster_summary": cluster_summary}
