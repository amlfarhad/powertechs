"""
Notebook-aligned skill naming utilities.
"""

from __future__ import annotations

import ast
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

from compute.artifact_lookup import find_artifact_file


TOKEN_SKIP = {
    "skill",
    "skills",
    "using",
    "system",
    "systems",
    "general",
    "new",
}

COMMON_TASK_VERBS = {
    "adjust",
    "analyze",
    "apply",
    "assemble",
    "assess",
    "build",
    "calibrate",
    "configure",
    "coordinate",
    "deploy",
    "design",
    "diagnose",
    "document",
    "evaluate",
    "generate",
    "implement",
    "inspect",
    "install",
    "maintain",
    "manage",
    "measure",
    "model",
    "monitor",
    "operate",
    "optimize",
    "oversee",
    "perform",
    "prepare",
    "program",
    "repair",
    "respond",
    "schedule",
    "supervise",
    "support",
    "test",
    "track",
    "train",
    "troubleshoot",
    "update",
    "use",
    "validate",
}

SMALL_WORDS = {"and", "or", "of", "for", "to", "in", "with", "on"}
UPPERCASE_TOKENS = {
    "ai",
    "ml",
    "vr",
    "ar",
    "bim",
    "hvac",
    "ev",
    "av",
    "gis",
    "gps",
    "cad",
    "plc",
    "dc",
    "ac",
    "iot",
}

SECTOR_FILE_CANDIDATES = {
    "energy": [
        "energy_task_dictionary_emerging_k10.xlsx",
        "energy_task_dictionary_k20.xlsx",
    ],
    "construction": [
        "const_task_dictionary_emerging_k25.xlsx",
        "const_task_dictionary_k20_FILTERED.xlsx",
    ],
    "transport": [
        "transport_task_dictionary_emerging_k8_LLM_GENERATED.xlsx",
        "transport_task_dictionary_k20_LLM_GENERATED.xlsx",
    ],
}

NOTEBOOK_FILES = [
    "Copy_of_PowerTechs_Project-2.ipynb",
    "Copy_of_PowerTechs_Project.ipynb",
]


def normalize_sector_name(value: str) -> str:
    text = (value or "").strip().lower()
    if text in {"transport", "transportation"}:
        return "transport"
    return text


def strip_skill_prefix(value: str) -> str:
    return re.sub(r"^\s*emerging\s+skill\s*:?\s*", "", str(value or ""), flags=re.I)


def normalize_skill_name(value: str) -> str:
    cleaned = strip_skill_prefix(value).lower()
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _format_word(word: str, index: int) -> str:
    normalized = word.lower()
    if normalized in UPPERCASE_TOKENS:
        return normalized.upper()
    if index > 0 and normalized in SMALL_WORDS:
        return normalized
    if word.isupper() and len(word) <= 5:
        return word
    return normalized[:1].upper() + normalized[1:]


def clean_display_skill_label(value: str) -> str:
    cleaned = strip_skill_prefix(value).strip(" \t\n\r\"'.,;:-")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return ""
    words = re.split(r"\s+", cleaned)
    return " ".join(_format_word(word, index) for index, word in enumerate(words))


def looks_like_task_label(value: str) -> bool:
    cleaned = strip_skill_prefix(value).strip()
    if not cleaned:
        return False
    if cleaned.endswith("."):
        return True
    if cleaned.count(",") >= 2:
        return True
    words = re.findall(r"[A-Za-z0-9&/-]+", cleaned.lower())
    if not words:
        return False
    if words[0] in COMMON_TASK_VERBS:
        return True
    if len(words) >= 8:
        return True
    if any(token in {"using", "while", "through", "across"} for token in words):
        return True
    return False


def _normalize_token(token: str) -> str:
    token = re.sub(r"[^a-z0-9]+", "", token.lower())
    if token.endswith("ies") and len(token) > 4:
        token = token[:-3] + "y"
    elif token.endswith("s") and len(token) > 3 and not token.endswith("ss"):
        token = token[:-1]
    return token


def tokenize_text(value: str) -> set[str]:
    tokens = set()
    for raw in re.findall(r"[A-Za-z0-9&]+", str(value).lower()):
        token = _normalize_token(raw)
        if token and token not in TOKEN_SKIP:
            tokens.add(token)
    return tokens


def parse_keyword_tokens(value: str) -> set[str]:
    text = str(value).strip()
    if not text:
        return set()

    if text.startswith("{") and text.endswith("}"):
        try:
            parsed = ast.literal_eval(text)
            if isinstance(parsed, (set, list, tuple)):
                return {
                    token
                    for item in parsed
                    for token in tokenize_text(str(item))
                }
        except (ValueError, SyntaxError):
            pass

    text = re.sub(r"^skill\s*:\s*", "", text, flags=re.IGNORECASE)
    parts = re.split(r"[,/]", text)
    tokens = set()
    for part in parts:
        tokens.update(tokenize_text(part))
    if tokens:
        return tokens
    return tokenize_text(text)


def _looks_like_keyword_blob(value: str) -> bool:
    text = str(value)
    return text.startswith("{") or text.lower().startswith("skill:") or text.count(",") >= 2


def _normalize_dictionary_rows(df: pd.DataFrame) -> list[tuple[str, set[str]]]:
    rows: list[tuple[str, set[str]]] = []
    for _, row in df.iterrows():
        left = str(row.iloc[0]).strip()
        right = str(row.iloc[1]).strip()
        if not left or not right or left == "nan" or right == "nan":
            continue

        if _looks_like_keyword_blob(left) and not _looks_like_keyword_blob(right):
            analyzed_name, keyword_blob = right, left
        elif _looks_like_keyword_blob(right):
            analyzed_name, keyword_blob = left, right
        else:
            analyzed_name, keyword_blob = left, right

        keyword_tokens = parse_keyword_tokens(keyword_blob)
        label_tokens = tokenize_text(analyzed_name)
        rows.append((analyzed_name, keyword_tokens | label_tokens))
    return rows


def _extract_skill_map_from_notebook(
    notebook_path: Path, expected_filename: str
) -> list[tuple[str, set[str]]]:
    if not notebook_path.exists():
        return []

    try:
        notebook = json.loads(notebook_path.read_text())
    except (OSError, json.JSONDecodeError):
        return []

    cells = notebook.get("cells", [])
    for cell in cells:
        source = "".join(cell.get("source", []))
        if expected_filename not in source or "skill_map = {" not in source:
            continue

        match = re.search(r"skill_map\s*=\s*(\{.*?\})\s*(?:\n\s*#|\n\s*data_list|\n\s*df_dict)", source, re.S)
        if not match:
            continue

        try:
            parsed = eval(match.group(1), {"__builtins__": {}, "set": set}, {})
        except Exception:
            continue

        if not isinstance(parsed, dict):
            continue

        rows: list[tuple[str, set[str]]] = []
        for analyzed_name, keyword_value in parsed.items():
            keyword_tokens = {
                token
                for item in (keyword_value if isinstance(keyword_value, (set, list, tuple)) else [keyword_value])
                for token in tokenize_text(str(item))
            }
            label_tokens = tokenize_text(str(analyzed_name))
            if keyword_tokens:
                rows.append((str(analyzed_name), keyword_tokens | label_tokens))
        if rows:
            return rows

    return []


@lru_cache(maxsize=16)
def load_sector_skill_dictionary(data_root: str, sector: str) -> list[tuple[str, set[str]]]:
    sector = normalize_sector_name(sector)
    filenames = SECTOR_FILE_CANDIDATES.get(sector, [])
    if not filenames:
        return []

    seen_names: set[str] = set()
    combined_rows: list[tuple[str, set[str]]] = []

    def append_rows(rows: list[tuple[str, set[str]]]) -> None:
        for analyzed_name, tokens in rows:
            key = analyzed_name.strip().lower()
            if not key or key in seen_names:
                continue
            seen_names.add(key)
            combined_rows.append((analyzed_name, tokens))

    for filename in filenames:
        path = find_artifact_file(data_root, filename)
        if path and path.exists():
            df = pd.read_excel(path)
            if df.shape[1] >= 2:
                append_rows(_normalize_dictionary_rows(df.iloc[:, :2]))
                continue

        for notebook_name in NOTEBOOK_FILES:
            notebook_path = find_artifact_file(data_root, notebook_name)
            if not notebook_path:
                continue
            rows = _extract_skill_map_from_notebook(notebook_path, filename)
            if rows:
                append_rows(rows)
                break

    return combined_rows


def map_keywords_to_notebook_skill(
    keywords: Iterable[str], sector: str, data_root: str
) -> Optional[str]:
    keyword_tokens = {
        token
        for keyword in keywords
        for token in parse_keyword_tokens(str(keyword))
    }
    if not keyword_tokens:
        return None

    entries = load_sector_skill_dictionary(data_root, sector)
    best_name: Optional[str] = None
    best_score = 0.0
    best_overlap = 0

    for analyzed_name, entry_tokens in entries:
        overlap = len(keyword_tokens & entry_tokens)
        if overlap == 0:
            continue
        score = overlap / max(len(keyword_tokens), 1) + overlap / max(len(entry_tokens), 1)
        if score > best_score or (score == best_score and overlap > best_overlap):
            best_name = analyzed_name
            best_score = score
            best_overlap = overlap

    if best_name and (best_overlap >= 2 or best_score >= 1.0):
        return best_name
    return None
