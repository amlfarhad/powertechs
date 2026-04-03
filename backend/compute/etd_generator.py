"""
ETD task generator using LLM.
Generates emerging task statements based on industry and technology trend context.
"""

from typing import List
import json

from openai import AsyncOpenAI

from config import get_settings
from api.schemas import ETDTaskCandidate
from compute.industry_etd_context import IndustryETDContext
from db.models import TechnologyTrend

settings = get_settings()


GENERATION_PROMPT = """You are an expert in workforce development and emerging technologies. Generate realistic, specific emerging task statements for an industry being reshaped by technological change.

Industry: {industry_name} (NAICS: {naics_code})
Sector: {sector}
Technology Trend Focus: {trend_name} ({trend_category})
Representative role families in this industry sector:
{role_families}

Generate {count} unique emerging task statements that:
1. Follow O*NET task format (action verb + object + context/purpose)
2. Are specific and measurable
3. Represent NEW tasks emerging from technology adoption (not existing tasks)
4. Are realistic for the 2025-2035 timeframe
5. Include technical specificity without being overly jargon-heavy
6. Are relevant across the selected industry and its role families, not just one job title

Format your response as a JSON array of objects with these fields:
- task_statement: The task description
- domain_source: The technology domain (e.g., "AI/ML", "Automation", "IoT", "Renewable Energy")
- time_horizon: "near" (1-3 years), "mid" (3-7 years), or "far" (7-10 years)
- relevance_score: 1-5 how relevant to the selected industry
- importance_score: 1-5 how important this task will be

Example format:
[
  {{
    "task_statement": "Configure machine learning models to optimize route planning for autonomous delivery vehicles.",
    "domain_source": "AI/ML",
    "time_horizon": "near",
    "relevance_score": 5,
    "importance_score": 4
  }}
]

Generate exactly {count} tasks. Return ONLY the JSON array, no additional text."""


async def generate_emerging_tasks(
    context: IndustryETDContext, trend: TechnologyTrend, count: int = 5
) -> List[ETDTaskCandidate]:
    """
    Generate emerging tasks using LLM.

    Args:
        context: Selected industry context
        trend: Technology trend to focus on
        count: Number of tasks to generate

    Returns:
        List of ETDTaskCandidate objects
    """
    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY not configured")

    client = AsyncOpenAI(api_key=settings.openai_api_key)

    prompt = GENERATION_PROMPT.format(
        industry_name=context.industry_name,
        naics_code=context.naics_code,
        sector=context.sector.title(),
        trend_name=trend.name,
        trend_category=trend.category,
        role_families=context.role_family_lines(),
        count=count,
    )

    response = await client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {
                "role": "system",
                "content": "You are a workforce development expert generating emerging task statements.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.7,
        max_tokens=2000,
    )

    content = response.choices[0].message.content.strip()

    # Parse JSON response
    try:
        # Handle potential markdown code blocks
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]

        tasks_data = json.loads(content)
    except json.JSONDecodeError:
        raise ValueError(f"Failed to parse LLM response as JSON: {content[:200]}")

    # Convert to ETDTaskCandidate objects
    tasks = []
    for task_data in tasks_data:
        tasks.append(
            ETDTaskCandidate(
                sector=context.sector,
                industry_naics=context.naics_code,
                trend_name=trend.name,
                task_statement=task_data["task_statement"],
                domain_source=task_data.get("domain_source", "Emerging Technology"),
                time_horizon=task_data.get("time_horizon", "mid"),
                relevance_score=task_data.get("relevance_score"),
                importance_score=task_data.get("importance_score"),
                validated=False,
            )
        )

    return tasks
