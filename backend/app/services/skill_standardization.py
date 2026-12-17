"""Skill name standardization and overlapping duplicate detection helpers."""
from __future__ import annotations

import re

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.skill import Skill

_SKILL_CANONICAL_ALIASES: dict[str, str] = {
    "js": "JavaScript",
    "javascript": "JavaScript",
    "es6": "JavaScript",
    "ts": "TypeScript",
    "typescript": "TypeScript",
    "py": "Python",
    "python": "Python",
    "python3": "Python",
    "reactjs": "React",
    "react.js": "React",
    "react": "React",
    "nodejs": "Node.js",
    "node": "Node.js",
    "node.js": "Node.js",
    "fastapi": "FastAPI",
    "springboot": "Spring Boot",
    "spring boot": "Spring Boot",
    "core java": "Java",
    "java": "Java",
    "c++": "C++",
    "cpp": "C++",
    "c#": "C#",
    "csharp": "C#",
    "dsa": "Data Structures & Algorithms",
    "data structures and algorithms": "Data Structures & Algorithms",
    "data structures & algorithms": "Data Structures & Algorithms",
    "html5": "HTML",
    "html": "HTML",
    "css3": "CSS",
    "css": "CSS",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "mongo": "MongoDB",
    "rest api": "REST APIs",
    "rest apis": "REST APIs",
    "restful apis": "REST APIs",
    "ml": "Machine Learning",
    "machine learning": "Machine Learning",
    "ai": "Artificial Intelligence",
    "artificial intelligence": "Artificial Intelligence",
    "git/github": "Git & GitHub",
    "git and github": "Git & GitHub",
    "git & github": "Git & GitHub",
    "aws": "AWS",
    "amazon web services": "AWS",
    "powerbi": "Power BI",
    "power bi": "Power BI",
    "oop": "Object-Oriented Programming",
    "oops": "Object-Oriented Programming",
    "object oriented programming": "Object-Oriented Programming",
    "object-oriented programming": "Object-Oriented Programming",
}


def normalize_skill_key(name: str) -> str:
    """Collapse case, spacing, and common punctuation for duplicate comparison."""
    cleaned = re.sub(r"\s+", " ", (name or "").strip().lower())
    return cleaned


def standardize_skill_name(name: str) -> str:
    """Return canonical display name when a known alias is entered, preserving custom names cleanly."""
    collapsed = re.sub(r"\s+", " ", (name or "").strip())
    key = collapsed.lower()
    if key in _SKILL_CANONICAL_ALIASES:
        return _SKILL_CANONICAL_ALIASES[key]
    return collapsed


def find_overlapping_skill(db: Session, name: str, *, exclude_id: int | None = None) -> Skill | None:
    """Detect case-insensitive, whitespace, or canonical-alias duplicates in the central skills table."""
    canonical = standardize_skill_name(name)
    candidates = {
        normalize_skill_key(name),
        normalize_skill_key(canonical),
    }
    # Include all alias keys that resolve to the same canonical name
    for alias_key, target in _SKILL_CANONICAL_ALIASES.items():
        if normalize_skill_key(target) == normalize_skill_key(canonical):
            candidates.add(alias_key)

    query = db.query(Skill)
    if exclude_id is not None:
        query = query.filter(Skill.id != exclude_id)
    for row in query.all():
        row_key = normalize_skill_key(row.name)
        row_canonical = normalize_skill_key(standardize_skill_name(row.name))
        if row_key in candidates or row_canonical in candidates:
            return row
    # Fallback direct SQL check for exact lower match
    exact = (
        db.query(Skill)
        .filter(func.lower(Skill.name) == canonical.lower())
        .filter(Skill.id != exclude_id if exclude_id is not None else True)
        .first()
    )
    return exact
