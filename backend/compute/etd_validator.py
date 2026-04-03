"""
ETD task validator using LLM.
Validates emerging task statements and groups them into skill-first outputs.
"""

from collections import defaultdict
from typing import List
import json

from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from api.schemas import (
    ETDGeneratedSkill,
    ETDSkillEvidence,
    ETDTaskCandidate,
    ETDValidationResult,
)
from compute.accepted_skills import (
    canonicalize_etd_skill_name,
    compute_task_fingerprint,
)
from compute.clustering import cluster_tasks, get_cluster_keywords, map_clusters_to_skills
from compute.industry_etd_context import IndustryETDContext, build_industry_etd_context

settings = get_settings()


VALIDATION_PROMPT = """You are an expert reviewer validating emerging task statements for workforce development research.

Evaluate this task statement for the industry "{industry_name}" (NAICS: {naics_code}) in the {sector} sector.
Technology trend focus: {trend_name}
Representative role families:
{role_families}

Task: "{task_statement}"
Domain: {domain_source}

Score each dimension from 1-5:
1. **Clarity** (1-5): Is the task clearly written and understandable?
2. **Specificity** (1-5): Is the task specific enough to be actionable?
3. **Relevance** (1-5): Is the task relevant to the selected industry and its task families?
4. **Realism** (1-5): Is this task realistic for the 2025-2035 timeframe?
5. **Novelty** (1-5): Does this represent a genuinely NEW task from technology adoption?
6. **O*NET Format** (1-5): Does it follow O*NET task format (action verb + object + context)?

A task passes validation if the overall average score is >= 3.5.

Respond ONLY with a JSON object:
{{
  "clarity": <score>,
  "specificity": <score>,
  "relevance": <score>,
  "realism": <score>,
  "novelty": <score>,
  "onet_format": <score>,
  "feedback": "<brief feedback if score < 3.5>"
}}"""


SKILL_NAMING_PROMPT = """You are naming an emerging workforce skill cluster.

Sector: {sector}
Top keywords: {keywords}
Supporting task statements:
{tasks}

Return one concise professional skill label in the same style as examples like:
- Biofuel Safety & Compliance
- Framing and Assembly
- Route Scheduling and Arrival Coordination

Rules:
1. Output only the skill name.
2. Do not prefix with "Emerging Skill".
3. Do not list keywords separated by commas.
4. Use title case.
5. Keep it under 6 words when possible.
"""


async def validate_single_task(
    task: ETDTaskCandidate,
    context: IndustryETDContext,
    client: AsyncOpenAI,
) -> ETDValidationResult:
    """Validate a single task using LLM."""

    prompt = VALIDATION_PROMPT.format(
        industry_name=context.industry_name,
        naics_code=context.naics_code,
        sector=context.sector.title(),
        trend_name=task.trend_name,
        role_families=context.role_family_lines(),
        task_statement=task.task_statement,
        domain_source=task.domain_source,
    )

    response = await client.chat.completions.create(
        model=settings.openai_validation_model,
        messages=[
            {
                "role": "system",
                "content": "You are a task validation expert. Respond only with JSON.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=500,
    )

    content = response.choices[0].message.content.strip()

    # Parse JSON
    try:
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        scores = json.loads(content)
    except json.JSONDecodeError:
        # Return failed validation on parse error
        return ETDValidationResult(
            task=task,
            scores={},
            overall_score=0,
            passed=False,
            feedback="Failed to parse validation response",
        )

    # Calculate overall score
    score_keys = [
        "clarity",
        "specificity",
        "relevance",
        "realism",
        "novelty",
        "onet_format",
    ]
    valid_scores = [scores.get(k, 3) for k in score_keys]
    overall_score = sum(valid_scores) / len(valid_scores)

    passed = overall_score >= settings.min_validation_score

    return ETDValidationResult(
        task_fingerprint=compute_task_fingerprint(task),
        task=task,
        scores=scores,
        overall_score=round(overall_score, 2),
        passed=passed,
        feedback=scores.get("feedback") if not passed else None,
    )


async def generate_skill_label_from_cluster(
    sector: str, keywords: list[str], tasks: list[str], client: AsyncOpenAI
) -> str:
    prompt = SKILL_NAMING_PROMPT.format(
        sector=sector.title(),
        keywords=", ".join(keywords[:6]),
        tasks="\n".join(f"- {task}" for task in tasks[:4]),
    )
    response = await client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {
                "role": "system",
                "content": "You are an expert workforce analyst. Return only the professional skill label.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
        max_tokens=40,
    )
    return response.choices[0].message.content.strip().strip('"')


async def validate_emerging_tasks(
    tasks: List[ETDTaskCandidate], db: AsyncSession
) -> List[ETDValidationResult]:
    """
    Validate multiple emerging tasks.

    Args:
        tasks: List of tasks to validate
        db: Database session for industry context lookup

    Returns:
        List of validation results
    """
    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY not configured")

    client = AsyncOpenAI(api_key=settings.openai_api_key)

    context_cache: dict[str, IndustryETDContext] = {}

    results = []
    for task in tasks:
        if task.industry_naics not in context_cache:
            context_cache[task.industry_naics] = await build_industry_etd_context(
                db, task.industry_naics
            )
        context = context_cache[task.industry_naics]

        result = await validate_single_task(task, context, client)
        results.append(result)

    return results


async def build_validated_skills(
    results: List[ETDValidationResult], db: AsyncSession
) -> List[ETDGeneratedSkill]:
    passed = [result for result in results if result.passed]
    if not passed:
        return []

    sector = passed[0].task.sector

    task_statements = [result.task.task_statement for result in passed]
    cluster_labels, vectorizer, kmeans = cluster_tasks(
        task_statements, k=min(settings.clustering_k, max(1, len(task_statements)))
    )
    cluster_keywords = get_cluster_keywords(vectorizer, kmeans, top_n=6)
    skill_names = map_clusters_to_skills(
        cluster_keywords,
        sector=sector,
        notebook_data_root=settings.precomputed_data_root,
        allow_fallback=False,
    )

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    grouped: dict[int, list[ETDValidationResult]] = defaultdict(list)
    for index, result in enumerate(passed):
        grouped[int(cluster_labels[index])].append(result)

    output: list[ETDGeneratedSkill] = []
    for cluster_id in sorted(grouped.keys()):
        group = grouped[cluster_id]
        keywords = cluster_keywords.get(cluster_id, [])
        raw_skill_name = skill_names.get(cluster_id, f"Unmapped Skill Cluster {cluster_id}")
        unmapped = raw_skill_name.startswith("Unmapped Skill Cluster")
        if unmapped:
            raw_skill_name = await generate_skill_label_from_cluster(
                sector=sector,
                keywords=keywords,
                tasks=[item.task.task_statement for item in group],
                client=client,
            )
        skill_name = await canonicalize_etd_skill_name(
            sector=sector,
            proposed_label=raw_skill_name,
            raw_label=raw_skill_name,
            top_keywords=keywords[:4],
            evidence_tasks=[item.task.task_statement for item in group],
            client=client,
        )

        average_score = round(
            sum(item.overall_score for item in group) / len(group), 2
        )
        evidence = [
            ETDSkillEvidence(
                task_fingerprint=item.task_fingerprint,
                task_statement=item.task.task_statement,
                domain_source=item.task.domain_source,
                time_horizon=item.task.time_horizon,
                overall_score=item.overall_score,
                feedback=item.feedback,
            )
            for item in sorted(group, key=lambda item: item.overall_score, reverse=True)
        ]
        output.append(
            ETDGeneratedSkill(
                cluster_id=cluster_id,
                skill_name=skill_name,
                raw_skill_name=raw_skill_name,
                task_count=len(group),
                top_keywords=keywords[:4],
                average_score=average_score,
                evidence=evidence,
                unmapped=unmapped,
            )
        )

    return output
