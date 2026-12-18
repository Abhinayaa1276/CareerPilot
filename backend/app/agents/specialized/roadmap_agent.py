"""Agent 5: Gemini-powered Agentic Roadmap Generation Agent with LangGraph checkpoint approval & fallback."""
from __future__ import annotations

from datetime import date, timedelta
import json
import logging
import re
from typing import Any, Callable
import uuid

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session, selectinload

from app.agents import llm_client
from app.agents.gemini_engine import (
    GeminiEngineResult,
    GeminiExecutionContext,
    is_gemini_configured,
    run_gemini_function_calling,
)
from app.agents.specialized.job_prep_agent import resolve_job_role, serialize_job_role
from app.agents.student_context import ensure_catalog_seeded, load_student_context, safe_json_loads
from app.models.module2 import JobRole, LearningRoadmap, RoadmapPhase, RoadmapTask
from app.models.resource import LearningResource
from app.models.skill import Skill, StudentSkill
from app.models.user import StudentProfile, User
from app.services.career_recommendation_seed import normalize_branch_code
from app.services.personalization_search_service import list_personalized_resources
from app.services.recommendation_service import get_role_detail_personalized

logger = logging.getLogger("careerpilot.roadmap_agent")


class _LLMPhaseSpec(BaseModel):
    phase_name: str = Field(min_length=2, max_length=180)
    learning_topics: list[str] = Field(min_length=2, max_length=6)
    milestones: list[str] = Field(default_factory=list, max_length=5)
    prerequisites: list[str] = Field(default_factory=list, max_length=4)
    daily_task: str = Field(min_length=3, max_length=500)
    estimated_duration: str = Field(min_length=2, max_length=80)
    priority: str = "high"
    completion_criteria: str = Field(default="", max_length=300)


class _LLMAgenticRoadmapSpec(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    career_goal: str | None = Field(default=None, max_length=160)
    target_role: str | None = Field(default=None, max_length=160)
    current_proficiency: int | None = Field(default=None, ge=0, le=5)
    required_proficiency: int | None = Field(default=None, ge=1, le=5)
    priority_skills: list[str] = Field(default_factory=list, max_length=12)
    phases: list[_LLMPhaseSpec] = Field(min_length=5, max_length=8)
    estimated_duration: str | None = Field(default=None, max_length=80)
    weekly_schedule: list[str] = Field(default_factory=list, max_length=12)
    recommended_resource_titles: list[str] = Field(default_factory=list, max_length=10)
    completion_criteria: list[str] = Field(default_factory=list, max_length=8)
    expected_outcomes: list[str] = Field(default_factory=list, max_length=8)
    missing_info: list[str] = Field(default_factory=list, max_length=10)
    evidence_used: list[str] = Field(default_factory=list, max_length=15)


_ROADMAP_SYSTEM_INSTRUCTION = """You are the CareerPilot Personalized Roadmap Generation Agent.
Your responsibility is to dynamically understand the authenticated student's career goals, current skill proficiencies, skill gaps, existing roadmaps, and verified database learning resources, and build an ordered, realistic multi-phase learning roadmap.

Operating rules:
1. You do NOT have the student's academic branch, recorded skills, career goals, existing roadmaps, skill gaps, or verified learning resources upfront. Inspect them dynamically using the provided read-only CareerPilot tools.
2. Inspect returned tool responses iteratively before finalizing:
   - Check `get_skill_learning_context` and `get_student_skills` to understand branch, goals, and proficiency levels.
   - Check `get_career_requirements` / `get_career_required_skills` and `identify_skill_gaps` / `get_stored_skill_gaps` to prioritize weak and missing skills and respect dependency order.
   - Check `get_existing_roadmap` and `get_roadmap_progress` to avoid duplicate phases or conflicting active roadmaps.
   - Check `search_skill_learning_resources` / `get_branch_specific_resources` for verified study materials.
   - Validate your candidate phase sequence and timeline using `evaluate_roadmap_coverage`. If `revision_needed` is true, revise the phases, topics, or duration before finalizing.
3. CRITICAL GROUNDING RULES:
   - NEVER invent resource URLs or providers not returned by database tools.
   - NEVER fabricate skill scores or assessment completion percentages.
   - Do NOT include project-recommendation lists; focus on ordered conceptual mastery, practical technical exercises, milestones, and verified learning resources.
   - Do NOT duplicate phase names or redundant milestones.
4. For job preparation roadmaps, return 6 to 8 ordered phases. For skill development roadmaps, return 5 to 6 sequential weekly phases.

Return ONLY valid JSON (no surrounding markdown fences) matching this structure:
{
  "title": "<concise roadmap title>",
  "career_goal": "<career goal or skill focus>",
  "target_role": "<target role or skill>",
  "current_proficiency": <integer 0..5>,
  "required_proficiency": <integer 1..5>,
  "priority_skills": ["<ordered skill names>"],
  "phases": [
    {
      "phase_name": "<Phase/Week N: clear non-duplicate title>",
      "learning_topics": ["<2 to 5 concrete topics>"],
      "milestones": ["<concrete checkpoints>"],
      "prerequisites": ["<prior phase or foundation prerequisite>"],
      "daily_task": "<daily actionable study drill without project recommendations>",
      "estimated_duration": "<e.g. '1 week' or '2 weeks'>",
      "priority": "<critical|high|medium|low>",
      "completion_criteria": "<how phase mastery is verified>"
    }
  ],
  "estimated_duration": "<e.g. '8 weeks (~8 hrs/week)'>",
  "weekly_schedule": ["<Week-by-week allocation summary>"],
  "recommended_resource_titles": ["<exact verified titles from database tools>"],
  "completion_criteria": ["<overall roadmap completion gates>"],
  "expected_outcomes": ["<measurable outcomes>"],
  "missing_info": ["<any missing profile fields or resource gaps>"],
  "evidence_used": ["<tool names inspected>"]
}
"""


def _job_phases_template(
    role_title: str,
    missing_skills: list[str],
    technical_topics: list[str],
    category: str | None = None,
) -> list[dict[str, Any]]:
    """Default 8-phase job preparation roadmap adapted to domain, role & missing skills."""
    lowered = role_title.lower()
    cat_lower = (category or "").lower()
    focus_missing = missing_skills[:4] or technical_topics[:4] or ["Core Foundations", "Applied Practice", "System Design", "Testing"]

    if lowered == "java developer":
        core_specs = [
            ("Phase 1: Programming Fundamentals", ["Core Java Syntax", "OOP & SOLID", "Collections & Exception Handling"], "Practice 2 OOP/Collections exercises daily (60 mins).", "1 week"),
            ("Phase 2: Data Structures and Algorithms", ["Arrays, Strings & Hashing", "Trees, Graphs & Recursion", "Sorting & Complexity Analysis"], "Solve 2 DSA coding problems per day and analyze complexity.", "2 weeks"),
            ("Phase 3: Database and SQL", ["Relational Normalization & Joins", "Indexes, Views & Transactions", "JDBC & Prepared Statements"], "Write 5 SQL query drills + 1 JDBC CRUD script.", "1 week"),
            ("Phase 4: Java Advanced Concepts", ["Generics & Streams API", "Multithreading & Concurrency", "JVM Memory & Design Patterns"], "Refactor a service using Streams and ExecutorService.", "1 week"),
            ("Phase 5: Spring Boot", ["Dependency Injection & REST Controllers", "Spring Data JPA & Validation", "JWT Security & Testing"], "Implement REST validation, data persistence, and endpoint tests.", "2 weeks"),
            ("Phase 6: Coding and Aptitude", ["Timed Coding Assessments", "Quantitative & Logical Reasoning", "Verbal & Analytical Puzzles"], "Complete 1 timed 30-min aptitude + coding drill daily.", "1 week"),
            ("Phase 7: Technical Interview Preparation", technical_topics[:3] or ["System Design Basics", "Core CS & DBMS", "Java Deep Dive"], "Review 10 architecture & language interview questions daily.", "1 week"),
            ("Phase 8: Mock Interviews", ["Live Coding Walkthrough", "Architecture Defense", "HR & Behavioral Communication"], "Run 2 timed mock interviews and log weak-area revisions.", "1 week"),
        ]
    elif any(k in lowered or k in cat_lower for k in ("embedded", "vlsi", "fpga", "firmware", "iot", "telecom", "hardware")):
        core_specs = [
            ("Phase 1: Low-Level Programming & Digital Logic", [focus_missing[0], "Digital Electronics & Bitwise Ops", "Pointers & Memory Safety"], "Practice bare-metal C/Verilog logic drills for 60 mins daily.", "1 week"),
            ("Phase 2: Hardware Architecture & Tooling", [focus_missing[1] if len(focus_missing) > 1 else "Microcontrollers & Peripherals", "Register Map & Datasheets"], "Study MCU/RTL datasheet blocks and write driver stubs.", "2 weeks"),
            ("Phase 3: Protocols & Real-Time Concepts", [focus_missing[2] if len(focus_missing) > 2 else "UART, SPI & I2C", "Interrupts, Timers & RTOS Basics"], "Implement and trace peripheral or timing-critical modules.", "1 week"),
            ("Phase 4: Domain Core & Signal Verification", technical_topics[:3] or ["Timing Analysis", "Board Bring-Up & Debugging"], f"Run targeted hardware/simulation exercises for {role_title}.", "2 weeks"),
            ("Phase 5: Firmware & RTL Integration Drills", ["Hardware-Software Co-Verification", "Validation Testbench", "Documentation"], f"Verify integrated timing and protocol checks for {role_title}.", "2 weeks"),
            ("Phase 6: Technical & Aptitude Drills", ["Core Electronics/Programming MCQs", "Numerical & Analytical Puzzles"], "Complete 1 timed technical + aptitude drill daily.", "1 week"),
            ("Phase 7: Technical Interview Preparation", technical_topics[1:4] or ["Hardware/Firmware Trade-offs", "Debugging Scenarios"], "Practice explaining datasheet and debugging workflows aloud.", "1 week"),
            ("Phase 8: Mock Interviews", ["Technical Design Walkthrough", "Behavioral STAR Stories"], "Run 2 timed technical + HR mock interviews.", "1 week"),
        ]
    elif any(k in lowered or k in cat_lower for k in ("electrical", "power system", "control system", "automation", "ev ", "renewable")):
        core_specs = [
            ("Phase 1: Electrical & Circuit Foundations", [focus_missing[0], "AC/DC Network Analysis", "Machines & Transformers"], "Solve circuit and machine analysis drills for 60 mins daily.", "1 week"),
            ("Phase 2: Power, Control & Instrumentation", [focus_missing[1] if len(focus_missing) > 1 else "Control Loops & Stability", "Power Electronics Basics"], "Model and verify transfer/power stages.", "2 weeks"),
            ("Phase 3: Simulation & CAD Tooling", [focus_missing[2] if len(focus_missing) > 2 else "MATLAB / Simulink", "Schematics & PLC Logic"], "Simulate 1 subsystem and inspect transient/load curves.", "1 week"),
            ("Phase 4: Standards, Protection & Safety", technical_topics[:3] or ["Switchgear & Protection", "Industrial Standards"], f"Review compliance and reliability calculations for {role_title}.", "2 weeks"),
            ("Phase 5: Applied Engineering Calculations", ["System Sizing & Load Flow", "Simulation Verification", "Technical Documentation"], f"Complete documented sizing and protection calculations for {role_title}.", "2 weeks"),
            ("Phase 6: Technical & Aptitude Drills", ["Core Electrical MCQs", "Quantitative & Analytical Reasoning"], "Complete daily core + aptitude timed practice sets.", "1 week"),
            ("Phase 7: Technical Interview Preparation", technical_topics[1:4] or ["Fault Analysis Scenarios", "Design Trade-offs"], "Practice solving real engineering sizing questions.", "1 week"),
            ("Phase 8: Mock Interviews", ["Design Defense Walkthrough", "Behavioral STAR Stories"], "Run 2 full technical + HR mock interviews.", "1 week"),
        ]
    elif any(k in lowered or k in cat_lower for k in ("mechanical", "cad", "manufacturing", "production", "robotics", "automotive", "civil", "structural", "bim", "quantity", "construction", "environmental", "planning")):
        core_specs = [
            ("Phase 1: Core Engineering Principles", [focus_missing[0], "Mechanics, Materials & Drafting Standards", "Units & Calculations"], "Complete 60 mins of core engineering fundamentals daily.", "1 week"),
            ("Phase 2: Design & Modeling Software", [focus_missing[1] if len(focus_missing) > 1 else "2D/3D CAD Drafting", "Modeling Best Practices & Tolerances"], "Produce clean parametric drawings/models with proper annotations.", "2 weeks"),
            ("Phase 3: Analysis, Codes & Processes", [focus_missing[2] if len(focus_missing) > 2 else "Simulation / Structural / Process Checks", "Industry Codes & Standards"], "Validate design calculations against standard safety factors.", "1 week"),
            ("Phase 4: Applied Specialization Workflow", technical_topics[:3] or ["Estimation / Optimization", "Quality Assurance"], f"Complete domain workflows tailored to {role_title}.", "2 weeks"),
            ("Phase 5: Comprehensive Design Calculations", ["Drawing & Code Package", "Calculation Verification", "Execution Plan"], f"Deliver verified engineering calculation sheets for {role_title}.", "2 weeks"),
            ("Phase 6: Technical & Aptitude Drills", ["Core Branch Technical MCQs", "Numerical & Spatial Reasoning"], "Complete daily domain MCQ + quantitative sets.", "1 week"),
            ("Phase 7: Technical Interview Preparation", technical_topics[1:4] or ["Case Study Walkthrough", "Field / Shop-Floor Scenarios"], "Review 10 core engineering interview scenarios daily.", "1 week"),
            ("Phase 8: Mock Interviews", ["Technical Calculation Review", "Behavioral STAR Stories"], "Run 2 full technical + HR mock sessions.", "1 week"),
        ]
    elif any(k in lowered or k in cat_lower for k in ("data", "analyst", "scientist", "machine learning", "ai", "nlp", "computer vision")):
        core_specs = [
            ("Phase 1: Data & Analytical Foundations", [focus_missing[0], "Python / SQL Essentials", "Probability & Descriptive Stats"], "Solve daily Python & SQL analytical exercises (60 mins).", "1 week"),
            ("Phase 2: Data Manipulation & Querying", [focus_missing[1] if len(focus_missing) > 1 else "Pandas / SQL Joins & Aggregations", "Data Cleaning & Validation"], "Clean and query a multi-table dataset daily.", "2 weeks"),
            ("Phase 3: Visualization & Modeling", [focus_missing[2] if len(focus_missing) > 2 else "BI Dashboards / ML Algorithms", "Feature Engineering & Metrics"], "Build charts or baseline models and evaluate metrics.", "1 week"),
            ("Phase 4: Applied Domain Specialization", technical_topics[:3] or ["Experimentation & Evaluation", "Model / Pipeline Validation"], f"Complete applied analytical labs for {role_title}.", "2 weeks"),
            ("Phase 5: End-to-End Pipeline Evaluation", ["Problem Framing & Clean Pipeline", "Evaluation Metrics & Validation", "Reproducible Documentation"], f"Verify reproducible evaluation benchmarks for {role_title}.", "2 weeks"),
            ("Phase 6: Coding, SQL & Aptitude", ["Timed SQL/Python Assessments", "Case-Based Quantitative Reasoning"], "Complete 1 timed SQL/Python + aptitude drill daily.", "1 week"),
            ("Phase 7: Technical Interview Preparation", technical_topics[1:4] or ["Metrics & A/B Trade-offs", "Model Debugging"], "Practice explaining insights and assumptions clearly.", "1 week"),
            ("Phase 8: Mock Interviews", ["Case Study Walkthrough", "Behavioral STAR Stories"], "Run 2 full analytical + HR mock interviews.", "1 week"),
        ]
    else:
        core_specs = [
            ("Phase 1: Programming & Core Foundations", [focus_missing[0], "Clean Modular Code", "Git Workflows"], f"Practice core {role_title} fundamentals for 60 mins daily.", "1 week"),
            ("Phase 2: Problem Solving & Data Structures", ["Arrays, Maps & Recursion", "Algorithmic Thinking", "Debugging"], "Solve 2 daily coding or analytical exercises.", "1 week"),
            ("Phase 3: Data Layer & Persistence", [focus_missing[1] if len(focus_missing) > 1 else "SQL & Data Modeling", "Queries & Schema Validation"], "Design and test persistent queries or pipelines.", "1 week"),
            ("Phase 4: Specialization Core", technical_topics[:3] or [focus_missing[-1], "API & System Integration"], f"Complete hands-on labs tailored to {role_title}.", "2 weeks"),
            ("Phase 5: Architecture & Integration Drills", ["End-to-End Architecture", "Automated Verification", "Documentation"], f"Verify integration tests and boundary checks for {role_title}.", "2 weeks"),
            ("Phase 6: Coding and Aptitude", ["Timed Assessments", "Quantitative & Analytical Drills"], "Complete daily timed quizzes and aptitude sets.", "1 week"),
            ("Phase 7: Technical Interview Preparation", technical_topics[2:5] or ["Trade-off Explanations", "Debugging Scenarios"], "Practice articulating design choices step-by-step.", "1 week"),
            ("Phase 8: Mock Interviews", ["Technical Mock Session", "Behavioral STAR Stories"], "Run 2 full mock sessions and close remaining gaps.", "1 week"),
        ]

    phases = []
    for idx, (name, topics, task, duration) in enumerate(core_specs, start=1):
        hits_missing = any(m.lower() in name.lower() or any(m.lower() in t.lower() for t in topics) for m in missing_skills)
        phases.append(
            {
                "phase_number": idx,
                "phase_name": name,
                "learning_topics": topics,
                "milestones": [f"Complete all daily drills in {name}."],
                "prerequisites": [core_specs[idx - 2][0]] if idx > 1 else [],
                "daily_task": task,
                "estimated_duration": duration,
                "priority": "critical" if hits_missing and missing_skills else ("high" if idx <= 5 else "medium"),
                "completion_criteria": f"Finish phase topics ({', '.join(topics[:2])}) and pass verification drill.",
            }
        )
    return phases


def _skill_weeks_template(skill_name: str, current_level: int) -> list[dict[str, Any]]:
    """Default 6-week skill development roadmap structure."""
    if skill_name.lower() == "python":
        specs = [
            ("Week 1: Python Fundamentals", ["Syntax, Variables & Control Flow", "Strings & Basic I/O"], "Complete 4 Python fundamentals drills (45 mins/day).", "1 week"),
            ("Week 2: Functions and Data Structures", ["Functions, Scope & Comprehensions", "Lists, Dicts, Sets & Tuples"], "Solve 3 data-structure transformation tasks daily.", "1 week"),
            ("Week 3: OOP and Exception Handling", ["Classes, Inheritance & Dataclasses", "Try/Except & Custom Exceptions"], "Model a multi-class Python module with validation.", "1 week"),
            ("Week 4: File Handling and Libraries", ["File I/O, JSON/CSV & Virtualenvs", "Standard Library & Pytest Basics"], "Write a file parser plus automated pytest checks.", "1 week"),
            ("Week 5: Applied Integration & Verification", ["API & Storage Integration", "Clean Refactoring"], "Complete edge-case integration and unit checks in Python.", "1 week"),
            ("Week 6: Assessment and Revision", ["Timed Python Quiz & Mock Assessment", "Weak-Topic Review"], "Complete final skill assessment and review weak areas.", "1 week"),
        ]
    else:
        specs = [
            (f"Week 1: {skill_name} Fundamentals", [f"{skill_name} Setup & Core Syntax", "Core Primitives & Flow"], f"Practice foundational {skill_name} exercises 45 mins/day.", "1 week"),
            (f"Week 2: Core Structures & Modularity", [f"{skill_name} Reusable Modules", "Core Collections & Patterns"], f"Implement 3 modular {skill_name} tasks.", "1 week"),
            (f"Week 3: Intermediate Concepts & Error Handling", ["Error Boundaries", "Validation & Clean State"], f"Refactor earlier {skill_name} exercises with robust error handling.", "1 week"),
            (f"Week 4: Applied Integration & Tooling", ["Ecosystem Libraries", "Persistence / API Integration"], f"Integrate {skill_name} with a real workflow or storage layer.", "1 week"),
            ("Week 5: Verification & Edge-Case Mastery", [f"{skill_name} Debugging", "Automated Checks"], f"Pass automated edge-case drills in {skill_name}.", "1 week"),
            ("Week 6: Assessment and Revision", ["Timed Assessment", "Weak-Topic Consolidation"], f"Take a {skill_name} assessment and close weak topics.", "1 week"),
        ]

    return [
        {
            "phase_number": idx,
            "phase_name": name,
            "learning_topics": topics,
            "milestones": [f"Demonstrate practical competency on {topics[0]}."],
            "prerequisites": [specs[idx - 2][0]] if idx > 1 else [],
            "daily_task": task,
            "estimated_duration": duration,
            "priority": "high" if current_level < 3 or idx <= 3 else "medium",
            "completion_criteria": f"Pass exercises and quizzes covering {', '.join(topics)}.",
        }
        for idx, (name, topics, task, duration) in enumerate(specs, start=1)
    ]


def serialize_learning_roadmap(roadmap: LearningRoadmap) -> dict[str, Any]:
    phases_out = []
    total_tasks = 0
    completed_tasks = 0
    for phase in roadmap.phases:
        tasks_out = []
        for t in phase.tasks:
            total_tasks += 1
            if t.completed:
                completed_tasks += 1
            tasks_out.append(
                {
                    "id": t.id,
                    "phase_id": t.phase_id,
                    "sequence": t.sequence,
                    "title": t.title,
                    "learning_topic": t.learning_topic,
                    "daily_task_description": t.daily_task_description,
                    "estimated_duration": t.estimated_duration,
                    "priority": t.priority,
                    "completion_status": t.completion_status,
                    "completed": t.completed,
                    "due_date": t.due_date,
                }
            )
        phases_out.append(
            {
                "id": phase.id,
                "phase_number": phase.phase_number,
                "phase_name": phase.phase_name,
                "learning_topics": safe_json_loads(phase.learning_topics_json, []),
                "estimated_duration": phase.estimated_duration,
                "priority": phase.priority,
                "completion_status": phase.completion_status,
                "tasks": tasks_out,
            }
        )

    completion_pct = round((completed_tasks / total_tasks) * 100, 1) if total_tasks else 0.0
    return {
        "id": roadmap.id,
        "student_id": roadmap.user_id,
        "roadmap_type": roadmap.roadmap_type,
        "target_job_or_skill": roadmap.target_job_or_skill,
        "title": roadmap.title,
        "learning_phase": roadmap.learning_phase,
        "daily_tasks_summary": roadmap.daily_tasks_summary,
        "learning_topics_summary": roadmap.learning_topics_summary,
        "estimated_duration": roadmap.estimated_duration,
        "priority": roadmap.priority,
        "completion_status": roadmap.completion_status,
        "start_date": roadmap.start_date,
        "target_completion_date": roadmap.target_completion_date,
        "completion_percent": completion_pct,
        "phases": phases_out,
    }


def _can_invoke_gemini(client_override: Any | None) -> bool:
    if client_override is not None:
        return True
    if not is_gemini_configured():
        return False
    fn = llm_client.is_llm_configured
    if getattr(fn, "__module__", "") != "app.agents.llm_client" and not fn():
        return False
    return True


def _build_roadmap_user_prompt(
    *,
    roadmap_type: str,
    target: str | None,
    duration_weeks: int,
    hours_per_week: int | None,
    student_branch: str | None,
    preferred_domain: str | None,
) -> str:
    """Build a privacy-minimized prompt with zero student PII or internal user IDs."""
    parts = [
        f"Design a personalized {roadmap_type.replace('_', ' ')} roadmap for the authenticated student.",
        f"Target duration: {duration_weeks} weeks.",
    ]
    if hours_per_week is not None:
        parts.append(f"Weekly study commitment: {hours_per_week} hours/week.")
    if target and target.strip():
        parts.append(f"Requested roadmap target: {target.strip()}")
    else:
        parts.append("No explicit target supplied; inspect student career goals and academic branch to determine the target.")
    if student_branch and student_branch.strip():
        parts.append(f"Registered academic branch: {student_branch.strip()}")
    if preferred_domain and preferred_domain.strip():
        parts.append(f"Preferred study domain: {preferred_domain.strip()}")
    parts.append(
        "Use CareerPilot tools to inspect student context, current skills, role requirements, gaps, "
        "existing roadmaps/progress, and verified resources; validate coverage before returning JSON."
    )
    return "\n".join(parts)


def _parse_agentic_roadmap_json(raw_text: str) -> _LLMAgenticRoadmapSpec | None:
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return None
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()

    candidate = cleaned
    if not candidate.startswith("{"):
        match = re.search(r"\{.*\}", candidate, flags=re.DOTALL)
        if match:
            candidate = match.group(0)

    try:
        data = json.loads(candidate)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None

    try:
        return _LLMAgenticRoadmapSpec.model_validate(data)
    except ValidationError:
        return None


def _verified_resources_for_roadmap(
    db: Session,
    user: User,
    *,
    roadmap_type: str,
    target: str,
) -> list[dict[str, Any]]:
    res = list_personalized_resources(
        db,
        user,
        role=target if roadmap_type == "job_preparation" else None,
        topic=target if roadmap_type == "skill_development" else None,
        verified_only=True,
    )
    items = [
        {
            "id": r.get("id"),
            "title": r.get("title"),
            "url": r.get("url"),
            "type": r.get("resource_type"),
            "difficulty": r.get("difficulty"),
            "provider": r.get("provider"),
            "is_verified": True,
        }
        for r in res.get("resources", [])
        if r.get("is_verified") and str(r.get("resource_type") or "").lower() != "project"
    ]
    return items[:8]


def _deduplicate_phases(phases_spec: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen_names: set[str] = set()
    cleaned: list[dict[str, Any]] = []
    for item in phases_spec:
        name = str(item.get("phase_name") or "").strip()
        if not name or name.lower() in seen_names:
            continue
        seen_names.add(name.lower())
        seen_topics: set[str] = set()
        topics: list[str] = []
        for t in item.get("learning_topics") or []:
            t_str = str(t).strip()
            if t_str and t_str.lower() not in seen_topics:
                seen_topics.add(t_str.lower())
                topics.append(t_str)
        if not topics:
            topics = [f"{name} Fundamentals"]
        cleaned.append(
            {
                "phase_number": len(cleaned) + 1,
                "phase_name": name,
                "learning_topics": topics,
                "milestones": item.get("milestones") or [f"Complete drills in {name}."],
                "prerequisites": item.get("prerequisites") or [],
                "daily_task": str(item.get("daily_task") or f"Study {topics[0]} for 45 mins daily.").strip(),
                "estimated_duration": str(item.get("estimated_duration") or "1 week").strip(),
                "priority": str(item.get("priority") or "high").strip().lower(),
                "completion_criteria": str(item.get("completion_criteria") or f"Complete {topics[0]} verification drills.").strip(),
            }
        )
    return cleaned


def _persist_roadmap_rows(
    db: Session,
    user: User,
    *,
    roadmap_type: str,
    resolved_target: str,
    title: str,
    phases_spec: list[dict[str, Any]],
    duration_weeks: int,
    start: date,
    target_end: date,
) -> LearningRoadmap:
    roadmap = LearningRoadmap(
        user_id=user.id,
        roadmap_type=roadmap_type,
        target_job_or_skill=resolved_target,
        title=title[:200],
        learning_phase=phases_spec[0]["phase_name"][:120],
        daily_tasks_summary=phases_spec[0]["daily_task"],
        learning_topics_summary=", ".join(phases_spec[0]["learning_topics"]),
        estimated_duration=f"{duration_weeks} weeks",
        priority="high",
        completion_status="in_progress",
        start_date=start,
        target_completion_date=target_end,
    )
    db.add(roadmap)
    db.flush()

    seq = 1
    for idx, p_spec in enumerate(phases_spec):
        phase = RoadmapPhase(
            roadmap_id=roadmap.id,
            phase_number=p_spec["phase_number"],
            phase_name=p_spec["phase_name"][:180],
            learning_topics_json=json.dumps(p_spec["learning_topics"]),
            estimated_duration=p_spec["estimated_duration"][:80],
            priority=p_spec["priority"][:20],
            completion_status="in_progress" if idx == 0 else "pending",
        )
        db.add(phase)
        db.flush()

        for topic in p_spec["learning_topics"]:
            db.add(
                RoadmapTask(
                    roadmap_id=roadmap.id,
                    phase_id=phase.id,
                    user_id=user.id,
                    sequence=seq,
                    title=f"{topic}"[:180],
                    learning_topic=topic[:160],
                    daily_task_description=p_spec["daily_task"],
                    estimated_duration="45 mins/day",
                    priority=p_spec["priority"][:20],
                    completion_status="pending",
                    completed=False,
                    due_date=start + timedelta(days=seq * 2),
                )
            )
            seq += 1

    db.commit()
    db.refresh(roadmap)
    return roadmap


def _assemble_roadmap_response(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    roadmap_type: str,
    target: str | None,
    start_date: date | None,
    duration_weeks: int,
    hours_per_week: int | None,
    force_new: bool,
    persist: bool,
    engine_res: GeminiEngineResult | None,
    parsed_spec: _LLMAgenticRoadmapSpec | None,
    mode: str,
    fallback_reason: str | None,
    run_id: str | None,
    pending_approval: dict[str, Any] | None = None,
    reused_or_persisted_row: LearningRoadmap | None = None,
) -> dict[str, Any]:
    ensure_catalog_seeded(db)
    start = start_date or date.today()
    target_end = start + timedelta(weeks=duration_weeks)
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    norm_branch = normalize_branch_code(profile.department if profile else None)

    missing_skills: list[str] = []
    tech_topics: list[str] = []
    role_category: str | None = None
    cur_proficiency = 0
    req_proficiency = 4

    if roadmap_type == "skill_development":
        resolved_target = (target or "Python").strip()
        cur_proficiency = int(student_ctx.get("skill_level_map", {}).get(resolved_target.lower(), 0))
        missing_skills = [resolved_target] if cur_proficiency < 4 else []
        default_title = f"{resolved_target} Skill Development Roadmap"
        default_phases = _skill_weeks_template(resolved_target, cur_proficiency)
    else:
        desired_target = (target or student_ctx.get("target_job_role") or "").strip()
        all_roles = db.query(JobRole).all()
        matched_role = None
        if desired_target:
            low = desired_target.lower()
            matched_role = next((r for r in all_roles if r.title.lower() == low), None) or next(
                (r for r in all_roles if low in r.title.lower() or r.title.lower() in low),
                None,
            )

        if matched_role or not desired_target:
            role = matched_role or resolve_job_role(
                db,
                job_title=target,
                fallback_title=student_ctx.get("target_job_role"),
            )
            resolved_target = role.title
            role_category = role.category
            role_data = serialize_job_role(role)
            tech_topics = role_data["technical_interview_topics"]
            detail = get_role_detail_personalized(db, user, role.id)
            if detail:
                req_rows = [r for r in detail.get("skill_rows", []) if not r.get("is_optional")]
                missing_skills = [r["skill_name"] for r in req_rows if r.get("status") != "completed"]
                if req_rows:
                    avg_cur = sum(int(r.get("current_level", 0) or 0) for r in req_rows) / len(req_rows)
                    cur_proficiency = round(avg_cur)
                    req_proficiency = max(3, round(sum(int(r.get("required_level", 4) or 4) for r in req_rows) / len(req_rows)))
        else:
            resolved_target = desired_target
            role_category = desired_target
            tech_topics = [
                f"{resolved_target} Architecture & Core Principles",
                "Problem Solving & Tooling",
                "System Design & Testing",
            ]
            missing_skills = [resolved_target, "Core Fundamentals", "Applied Practice"]

        default_title = f"{resolved_target} Job Preparation Roadmap"
        default_phases = _job_phases_template(
            resolved_target,
            missing_skills,
            tech_topics,
            category=role_category,
        )

    verified_resources = _verified_resources_for_roadmap(
        db,
        user,
        roadmap_type=roadmap_type,
        target=resolved_target,
    )

    missing_info: list[str] = []
    if not (profile and profile.department):
        missing_info.append("department")
    if not (student_ctx.get("skills") or []):
        missing_info.append("recorded_skills")
    if not verified_resources:
        missing_info.append(f"missing_verified_resources:{resolved_target}")

    if mode in {"gemini_agentic", "gemini_single_shot"} and parsed_spec is not None:
        title = parsed_spec.title
        raw_phases = [p.model_dump() for p in parsed_spec.phases]
        phases_spec = _deduplicate_phases(raw_phases)
        if len(phases_spec) < 5:
            phases_spec = default_phases
        priority_skills = parsed_spec.priority_skills or missing_skills[:6] or [resolved_target]
        weekly_schedule = parsed_spec.weekly_schedule or [
            f"{p['phase_name']} ({p['estimated_duration']})" for p in phases_spec
        ]
        completion_criteria = parsed_spec.completion_criteria or [
            f"Complete all {len(phases_spec)} ordered phases and verify mastery on {resolved_target}."
        ]
        expected_outcomes = parsed_spec.expected_outcomes or [
            f"Build readiness toward proficiency {req_proficiency}/5 for {resolved_target}."
        ]
        for note in parsed_spec.missing_info:
            if note and note not in missing_info:
                missing_info.append(note)
        # Reconcile resource titles strictly against verified DB rows
        res_by_title = {str(r["title"]).strip().lower(): r for r in verified_resources}
        matched_res = [
            res_by_title[t.strip().lower()]
            for t in parsed_spec.recommended_resource_titles
            if t and t.strip().lower() in res_by_title
        ]
        recommended_resources = matched_res or verified_resources
    else:
        title = default_title
        phases_spec = _deduplicate_phases(default_phases)
        priority_skills = missing_skills[:6] or [resolved_target]
        weekly_schedule = [f"{p['phase_name']} ({p['estimated_duration']})" for p in phases_spec]
        completion_criteria = [
            "Complete phase exercises in dependency order.",
            f"Demonstrate proficiency improvements on {resolved_target} via Practical Assessment & Daily Quiz.",
        ]
        expected_outcomes = [
            f"Close priority skill gaps ({', '.join(priority_skills[:3])}) for {resolved_target}."
        ]
        recommended_resources = verified_resources

    effective_hours = hours_per_week or 8
    persisted_row: LearningRoadmap | None = reused_or_persisted_row
    draft_only = not persist or mode == "approval_required"

    if persisted_row is None and persist and mode != "approval_required":
        # Avoid silent duplicate active roadmaps for the same target unless force_new=True
        existing_same = None
        if not force_new:
            candidates = (
                db.query(LearningRoadmap)
                .options(selectinload(LearningRoadmap.phases).selectinload(RoadmapPhase.tasks))
                .filter(
                    LearningRoadmap.user_id == user.id,
                    LearningRoadmap.roadmap_type == roadmap_type,
                    LearningRoadmap.completion_status != "completed",
                )
                .order_by(LearningRoadmap.id.desc())
                .all()
            )
            existing_same = next(
                (
                    rm
                    for rm in candidates
                    if (rm.target_job_or_skill or "").strip().lower() == resolved_target.lower()
                ),
                None,
            )

        if existing_same is not None:
            persisted_row = existing_same
        else:
            persisted_row = _persist_roadmap_rows(
                db,
                user,
                roadmap_type=roadmap_type,
                resolved_target=resolved_target,
                title=title,
                phases_spec=phases_spec,
                duration_weeks=duration_weeks,
                start=start,
                target_end=target_end,
            )

    if persisted_row is not None:
        serialized = serialize_learning_roadmap(persisted_row)
    else:
        # Read-only draft response matching LearningRoadmapOut without persisting DB rows
        seq = 1
        draft_phases = []
        for idx, p in enumerate(phases_spec):
            draft_tasks = []
            for topic in p["learning_topics"]:
                draft_tasks.append(
                    {
                        "id": 0,
                        "phase_id": 0,
                        "sequence": seq,
                        "title": topic,
                        "learning_topic": topic,
                        "daily_task_description": p["daily_task"],
                        "estimated_duration": "45 mins/day",
                        "priority": p["priority"],
                        "completion_status": "pending",
                        "completed": False,
                        "due_date": start + timedelta(days=seq * 2),
                    }
                )
                seq += 1
            draft_phases.append(
                {
                    "id": 0,
                    "phase_number": p["phase_number"],
                    "phase_name": p["phase_name"],
                    "learning_topics": p["learning_topics"],
                    "estimated_duration": p["estimated_duration"],
                    "priority": p["priority"],
                    "completion_status": "in_progress" if idx == 0 else "pending",
                    "tasks": draft_tasks,
                }
            )
        serialized = {
            "id": 0,
            "student_id": user.id,
            "roadmap_type": roadmap_type,
            "target_job_or_skill": resolved_target,
            "title": title,
            "learning_phase": phases_spec[0]["phase_name"],
            "daily_tasks_summary": phases_spec[0]["daily_task"],
            "learning_topics_summary": ", ".join(phases_spec[0]["learning_topics"]),
            "estimated_duration": f"{duration_weeks} weeks",
            "priority": "high",
            "completion_status": "draft" if draft_only else "in_progress",
            "start_date": start,
            "target_completion_date": target_end,
            "completion_percent": 0.0,
            "phases": draft_phases,
        }

    tool_trace_payload = [
        {
            "iteration": item.iteration,
            "call_index": item.call_index,
            "tool_name": item.tool_name,
            "arguments": item.arguments,
            "status": item.status,
            "duration_ms": item.duration_ms,
            "error_message": item.error_message,
        }
        for item in (engine_res.tool_trace if engine_res else [])
    ]

    agent_telemetry: dict[str, Any] = {
        "execution_mode": mode,
        "engine_execution_mode": engine_res.execution_mode if engine_res else "deterministic_fallback",
        "is_agentic": mode == "gemini_agentic",
        "approval_required": mode == "approval_required",
        "persisted": persisted_row is not None,
        "student_branch": norm_branch,
        "model": engine_res.model if engine_res else None,
        "iterations": engine_res.iterations if engine_res else 0,
        "tool_calls_count": engine_res.tool_calls_count if engine_res else 0,
        "tools_called": [item["tool_name"] for item in tool_trace_payload],
        "tool_trace": tool_trace_payload,
        "retry_count": engine_res.retry_count if engine_res else 0,
        "duration_ms": engine_res.duration_ms if engine_res else 0,
        "token_usage": engine_res.token_usage if engine_res else {},
        "fallback_reason": fallback_reason,
        "missing_info": missing_info,
        "evidence_used": (
            parsed_spec.evidence_used
            if parsed_spec and parsed_spec.evidence_used
            else ["student_profile", "career_catalog", "skill_gaps"]
        ),
    }

    serialized["execution_mode"] = mode
    serialized["langsmith_run_id"] = run_id
    serialized["draft_only"] = persisted_row is None
    serialized["pending_approval"] = pending_approval
    serialized["agent_telemetry"] = agent_telemetry
    serialized["roadmap_details"] = {
        "career_goal": (profile.career_goal if profile and profile.career_goal else resolved_target),
        "target_role": resolved_target,
        "current_proficiency": cur_proficiency,
        "required_proficiency": req_proficiency,
        "priority_skills": priority_skills,
        "estimated_duration": f"{duration_weeks} weeks (~{effective_hours} hrs/week)",
        "weekly_schedule": weekly_schedule,
        "recommended_resources": recommended_resources,
        "completion_criteria": completion_criteria,
        "expected_outcomes": expected_outcomes,
        "phase_metadata": [
            {
                "phase_name": p["phase_name"],
                "milestones": p.get("milestones", []),
                "prerequisites": p.get("prerequisites", []),
                "completion_criteria": p.get("completion_criteria", ""),
            }
            for p in phases_spec
        ],
        "missing_info": missing_info,
    }

    logger.info(
        "roadmap_generation_agent completed type=%s target=%s branch=%s mode=%s tool_calls=%s persisted=%s",
        roadmap_type,
        resolved_target,
        norm_branch,
        mode,
        agent_telemetry["tool_calls_count"],
        persisted_row is not None,
    )
    return serialized


def finalize_resumed_roadmap_plan(
    *,
    db: Session,
    user: User,
    engine_res: GeminiEngineResult,
    execution_id: str,
    roadmap_type: str = "job_preparation",
    target: str | None = None,
    duration_weeks: int = 8,
) -> dict[str, Any]:
    """Assemble final LearningRoadmapOut after server-controlled LangGraph approval resume."""
    refreshed_ctx = load_student_context(db, user)
    parsed_spec: _LLMAgenticRoadmapSpec | None = None
    mode = "structured_fallback"
    fallback_reason: str | None = None

    if engine_res.ok:
        parsed_spec = _parse_agentic_roadmap_json(engine_res.answer or "")
        if parsed_spec is not None:
            mode = engine_res.execution_mode
        else:
            fallback_reason = "unparseable_gemini_output"
    else:
        fallback_reason = engine_res.error_reason or engine_res.execution_mode

    # Locate the roadmap row created during locked approval execution if present
    persisted_row = (
        db.query(LearningRoadmap)
        .options(selectinload(LearningRoadmap.phases).selectinload(RoadmapPhase.tasks))
        .filter(LearningRoadmap.user_id == user.id, LearningRoadmap.roadmap_type == roadmap_type)
        .order_by(LearningRoadmap.id.desc())
        .first()
    )

    return _assemble_roadmap_response(
        db,
        user,
        refreshed_ctx,
        roadmap_type=roadmap_type,
        target=target,
        start_date=None,
        duration_weeks=duration_weeks,
        hours_per_week=None,
        force_new=False,
        persist=True,
        engine_res=engine_res,
        parsed_spec=parsed_spec,
        mode=mode,
        fallback_reason=fallback_reason,
        run_id=execution_id,
        pending_approval=None,
        reused_or_persisted_row=persisted_row,
    )


def run_roadmap_generation_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    roadmap_type: str = "job_preparation",
    target: str | None = None,
    start_date: date | None = None,
    duration_weeks: int = 8,
    hours_per_week: int | None = None,
    force_new: bool = False,
    persist: bool = True,
    require_approval: bool = False,
    use_llm: bool = True,
    client_override: Any | None = None,
    max_iterations: int | None = None,
    max_tool_calls: int | None = None,
    max_duration_seconds: float | None = None,
    cancelled_check: Callable[[], bool] | None = None,
    checkpoint_db_path: str | None = None,
) -> dict[str, Any]:
    """Generate a personalized Job Preparation or Skill Development roadmap via Gemini tool calling."""
    llm_client.configure_langsmith_env()
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    norm_branch = normalize_branch_code(profile.department if profile else None)

    engine_res: GeminiEngineResult | None = None
    parsed_spec: _LLMAgenticRoadmapSpec | None = None
    mode = "structured_fallback"
    fallback_reason: str | None = None
    pending_approval: dict[str, Any] | None = None
    run_id: str | None = None

    if use_llm and _can_invoke_gemini(client_override):
        from app.agents.tools.registry import get_tools_for_agent

        all_tools = get_tools_for_agent("roadmap_generation_agent", db=db, role=user.role)
        # Only expose student_confirm write tool when explicitly running the checkpointed approval flow
        tools = all_tools if require_approval else [t for t in all_tools if t.permission_level == "read_only"]
        execution_id = f"roadmap-{uuid.uuid4().hex[:12]}"
        run_id = execution_id
        user_prompt = _build_roadmap_user_prompt(
            roadmap_type=roadmap_type,
            target=target,
            duration_weeks=duration_weeks,
            hours_per_week=hours_per_week,
            student_branch=norm_branch,
            preferred_domain=profile.preferred_domain if profile else None,
        )

        if require_approval:
            from app.services.approval_service import start_agent_checkpointed

            engine_res, pending_approval = start_agent_checkpointed(
                db=db,
                user=user,
                agent_name="roadmap_generation_agent",
                tools=tools,
                execution_id=execution_id,
                system_instruction=_ROADMAP_SYSTEM_INSTRUCTION,
                user_prompt=user_prompt,
                context_args={
                    "roadmap_type": roadmap_type,
                    "target": target,
                    "duration_weeks": duration_weeks,
                },
                max_iterations=max_iterations,
                max_tool_calls=max_tool_calls,
                max_duration_seconds=max_duration_seconds,
                client_override=client_override,
                cancelled_check=cancelled_check,
                checkpoint_db_path=checkpoint_db_path,
            )
        else:
            exec_ctx = GeminiExecutionContext(
                user_id=user.id,
                role=user.role,
                execution_id=execution_id,
                agent_name="roadmap_generation_agent",
                cancelled_check=cancelled_check,
            )
            engine_res = run_gemini_function_calling(
                system_instruction=_ROADMAP_SYSTEM_INSTRUCTION,
                user_prompt=user_prompt,
                tools=tools,
                context=exec_ctx,
                max_iterations=max_iterations,
                max_tool_calls=max_tool_calls,
                max_duration_seconds=max_duration_seconds,
                client_override=client_override,
            )

        if pending_approval is not None and engine_res and engine_res.execution_mode == "approval_required":
            mode = "approval_required"
            fallback_reason = engine_res.error_reason
        elif engine_res and engine_res.ok:
            parsed_spec = _parse_agentic_roadmap_json(engine_res.answer or "")
            if parsed_spec is not None:
                mode = engine_res.execution_mode
            else:
                mode = "structured_fallback"
                fallback_reason = "unparseable_gemini_output"
        elif engine_res is not None:
            mode = "structured_fallback"
            fallback_reason = engine_res.error_reason or engine_res.execution_mode
    else:
        fallback_reason = "llm_disabled" if not use_llm else "gemini_not_configured"

    return _assemble_roadmap_response(
        db,
        user,
        student_ctx,
        roadmap_type=roadmap_type,
        target=target,
        start_date=start_date,
        duration_weeks=duration_weeks,
        hours_per_week=hours_per_week,
        force_new=force_new,
        persist=persist,
        engine_res=engine_res,
        parsed_spec=parsed_spec,
        mode=mode,
        fallback_reason=fallback_reason,
        run_id=run_id,
        pending_approval=pending_approval,
    )


def update_roadmap_task_status(
    db: Session,
    user: User,
    task_id: int,
    *,
    completed: bool,
    completion_status: str | None = None,
) -> dict[str, Any] | None:
    """Update task completion and recalculate phase & roadmap status deterministically."""
    task = (
        db.query(RoadmapTask)
        .filter(RoadmapTask.id == task_id, RoadmapTask.user_id == user.id)
        .first()
    )
    if not task:
        return None

    task.completed = completed
    task.completion_status = completion_status or ("completed" if completed else "pending")
    db.flush()

    phase = db.get(RoadmapPhase, task.phase_id)
    if phase:
        phase_tasks = db.query(RoadmapTask).filter(RoadmapTask.phase_id == phase.id).all()
        if phase_tasks and all(t.completed for t in phase_tasks):
            phase.completion_status = "completed"
        elif any(t.completed for t in phase_tasks):
            phase.completion_status = "in_progress"
        else:
            phase.completion_status = "pending"

    roadmap = db.get(LearningRoadmap, task.roadmap_id)
    if roadmap:
        all_tasks = db.query(RoadmapTask).filter(RoadmapTask.roadmap_id == roadmap.id).all()
        if all_tasks and all(t.completed for t in all_tasks):
            roadmap.completion_status = "completed"
        else:
            roadmap.completion_status = "in_progress"
        active_phase = (
            db.query(RoadmapPhase)
            .filter(RoadmapPhase.roadmap_id == roadmap.id, RoadmapPhase.completion_status != "completed")
            .order_by(RoadmapPhase.phase_number.asc())
            .first()
        )
        if active_phase:
            roadmap.learning_phase = active_phase.phase_name
        elif roadmap.phases:
            roadmap.learning_phase = roadmap.phases[-1].phase_name

    db.commit()
    db.refresh(roadmap)
    return serialize_learning_roadmap(roadmap)
