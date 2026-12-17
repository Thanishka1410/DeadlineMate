"""Deterministic validation and normalization helpers."""

import re


def normalize_text(text: str) -> str:
    """Collapse extra whitespace and trim text."""
    return re.sub(r"\s+", " ", text).strip()


def normalize_title_for_matching(title: str) -> str:
    """Normalize a task title for future duplicate detection."""
    lowered = title.lower().strip()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", lowered)
    return re.sub(r"\s+", " ", cleaned).strip()
