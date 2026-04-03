"""
Task clustering using TF-IDF + KMeans.
Ported from powertechs_autopilot/analytics_agents.py
"""

from typing import List, Dict, Tuple, Optional
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
import re


def preprocess_task(text: str) -> str:
    """Preprocess task text for clustering."""
    text = text.lower()
    text = re.sub(r"[^a-z\s]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def cluster_tasks(
    task_statements: List[str], k: int = 20, min_df: int = 2, max_df: float = 0.8
) -> Tuple[np.ndarray, TfidfVectorizer, KMeans]:
    """
    Cluster task statements using TF-IDF vectorization and KMeans.

    Args:
        task_statements: List of task statement strings
        k: Number of clusters
        min_df: Minimum document frequency for TF-IDF
        max_df: Maximum document frequency for TF-IDF

    Returns:
        Tuple of (cluster_labels, vectorizer, kmeans_model)
    """
    # Preprocess
    processed = [preprocess_task(t) for t in task_statements]

    # Adjust min_df if we have few documents
    actual_min_df = min(min_df, max(1, len(processed) // 10))

    # TF-IDF vectorization
    vectorizer = TfidfVectorizer(
        stop_words="english",
        min_df=actual_min_df,
        max_df=max_df,
        ngram_range=(1, 2),
        max_features=5000,
    )

    tfidf_matrix = vectorizer.fit_transform(processed)

    # Adjust k if we have fewer documents than clusters
    actual_k = min(k, len(processed))

    # KMeans clustering
    kmeans = KMeans(n_clusters=actual_k, random_state=42, n_init=10, max_iter=300)

    cluster_labels = kmeans.fit_predict(tfidf_matrix)

    return cluster_labels, vectorizer, kmeans


def get_cluster_keywords(
    vectorizer: TfidfVectorizer, kmeans: KMeans, top_n: int = 6
) -> Dict[int, List[str]]:
    """
    Extract top keywords for each cluster from cluster centroids.

    Args:
        vectorizer: Fitted TF-IDF vectorizer
        kmeans: Fitted KMeans model
        top_n: Number of top keywords per cluster

    Returns:
        Dict mapping cluster_id to list of keywords
    """
    feature_names = vectorizer.get_feature_names_out()
    cluster_keywords = {}

    for cluster_id, centroid in enumerate(kmeans.cluster_centers_):
        # Get top feature indices
        top_indices = centroid.argsort()[-top_n:][::-1]
        keywords = [feature_names[i] for i in top_indices]
        cluster_keywords[cluster_id] = keywords

    return cluster_keywords


def map_clusters_to_skills(
    cluster_keywords: Dict[int, List[str]],
    sector: Optional[str] = None,
    notebook_data_root: Optional[str] = None,
    domain_hints: Optional[Dict[str, str]] = None,
    allow_fallback: bool = True,
) -> Dict[int, str]:
    """
    Map cluster keywords to professional skill names.

    Uses rule-based mapping with fallback to keyword concatenation.

    Args:
        cluster_keywords: Dict mapping cluster_id to keywords
        domain_hints: Optional domain-specific mappings

    Returns:
        Dict mapping cluster_id to skill name
    """
    from compute.skill_naming import map_keywords_to_notebook_skill

    # Default domain mappings (can be expanded)
    default_mappings = {
        # Solar/Energy
        frozenset(["solar", "pv", "photovoltaic"]): "Solar PV Systems",
        frozenset(["battery", "storage", "energy"]): "Energy Storage Systems",
        frozenset(["grid", "smart", "distribution"]): "Smart Grid Management",
        frozenset(["wind", "turbine"]): "Wind Energy Systems",
        frozenset(["hydrogen", "fuel", "cell"]): "Hydrogen Fuel Systems",
        # Transportation
        frozenset(["autonomous", "vehicle", "av"]): "Autonomous Vehicle Systems",
        frozenset(["electric", "ev", "charging"]): "Electric Vehicle Infrastructure",
        frozenset(["drone", "uav", "unmanned"]): "Drone/UAV Operations",
        frozenset(["logistics", "supply", "chain"]): "Smart Logistics",
        frozenset(["fleet", "management", "telematics"]): "Fleet Telematics",
        # Construction
        frozenset(["bim", "building", "information"]): "Building Information Modeling",
        frozenset(["prefab", "modular", "offsite"]): "Modular Construction",
        frozenset(["concrete", "3d", "printing"]): "3D Construction Printing",
        frozenset(["safety", "wearable", "iot"]): "Smart Safety Systems",
        frozenset(["robotics", "automation", "construction"]): "Construction Robotics",
        # Cross-cutting
        frozenset(["ai", "machine", "learning"]): "AI/ML Applications",
        frozenset(["data", "analytics", "monitoring"]): "Data Analytics & Monitoring",
        frozenset(["cybersecurity", "security", "network"]): "Cybersecurity",
        frozenset(["sensor", "iot", "connected"]): "IoT Sensor Networks",
    }

    if domain_hints:
        # Convert domain_hints to frozenset format and add
        for keywords_str, skill_name in domain_hints.items():
            key = frozenset(keywords_str.lower().split())
            default_mappings[key] = skill_name

    skill_names = {}

    for cluster_id, keywords in cluster_keywords.items():
        if sector and notebook_data_root:
            notebook_name = map_keywords_to_notebook_skill(
                keywords, sector, notebook_data_root
            )
            if notebook_name:
                skill_names[cluster_id] = notebook_name
                continue
            if not allow_fallback:
                skill_names[cluster_id] = f"Unmapped Skill Cluster {cluster_id}"
                continue

        keyword_set = frozenset(w.lower() for w in keywords)

        # Try to match with known mappings
        best_match = None
        best_overlap = 0

        for mapping_keys, skill_name in default_mappings.items():
            overlap = len(keyword_set & mapping_keys)
            if overlap > best_overlap:
                best_overlap = overlap
                best_match = skill_name

        if best_match and best_overlap >= 2:
            skill_names[cluster_id] = best_match
        else:
            # Fallback: create name from top keywords
            clean_keywords = [k.title() for k in keywords[:3]]
            skill_names[cluster_id] = " ".join(clean_keywords)

    return skill_names


def compute_cluster_summary(
    tasks_data: List[dict],
    cluster_keywords: Dict[int, List[str]],
    skill_names: Dict[int, str],
) -> List[dict]:
    """
    Compute summary statistics for each cluster.

    Args:
        tasks_data: List of task dicts with cluster_id
        cluster_keywords: Keywords per cluster
        skill_names: Skill names per cluster

    Returns:
        List of cluster summary dicts
    """
    from collections import Counter

    cluster_counts = Counter(t["cluster_id"] for t in tasks_data)

    summaries = []
    for cluster_id in sorted(cluster_counts.keys()):
        summaries.append(
            {
                "cluster_id": cluster_id,
                "skill_name": skill_names.get(cluster_id, f"Cluster {cluster_id}"),
                "task_count": cluster_counts[cluster_id],
                "top_keywords": cluster_keywords.get(cluster_id, []),
            }
        )

    return summaries
