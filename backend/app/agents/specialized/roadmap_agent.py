"""Agent 5: Roadmap Generation Agent supporting 8-phase Job Prep & 6-week Skill Dev roadmaps."""
from __future__ import annotations

from datetime import date, timedelta
import json
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.llm_client import invoke_structured_llm
from app.agents.specialized.job_prep_agent import resolve_job_role, serialize_job_role
from app.agents.specialized.skill_analysis_agent import run_skill_analysis_agent
from app.agents.student_context import safe_json_loads
from app.models.module2 import JobRole, LearningRoadmap, RoadmapPhase, RoadmapTask
from app.models.user import User


class _LLMPhaseSpec(BaseModel):
    phase_name: str
    learning_topics: list[str] = Field(min_length=2, max_length=5)
    daily_task: str
    estimated_duration: str
    priority: str = "high"


class _LLMRoadmapSpec(BaseModel):
    title: str
    phases: list[_LLMPhaseSpec] = Field(min_length=5, max_length=8)


def _job_phases_template(
    role_title: str,
    missing_skills: list[str],
    technical_topics: list[str],
    category: str | None = None,
) -> list[dict[str, Any]]:
    """Default 8-phase job preparation roadmap structure adapted to domain, role & missing skills."""
    lowered = role_title.lower()
    cat_lower = (category or "").lower()
    focus_missing = missing_skills[:4] or technical_topics[:4] or ["Core Foundations", "Applied Practice", "System Design", "Testing"]

    if lowered == "java developer":
        core_specs = [
            ("Phase 1: Programming Fundamentals", ["Core Java Syntax", "OOP & SOLID", "Collections & Exception Handling"], "Practice 2 OOP/Collections exercises daily (60 mins).", "1 week"),
            ("Phase 2: Data Structures and Algorithms", ["Arrays, Strings & Hashing", "Trees, Graphs & Recursion", "Sorting & Complexity Analysis"], "Solve 2 DSA coding problems per day and analyze complexity.", "2 weeks"),
            ("Phase 3: Database and SQL", ["Relational Normalization & Joins", "Indexes, Views & Transactions", "JDBC & Prepared Statements"], "Write 5 SQL query drills + 1 JDBC CRUD script.", "1 week"),
            ("Phase 4: Java Advanced Concepts", ["Generics & Streams API", "Multithreading & Concurrency", "JVM Memory & Design Patterns"], "Refactor a service using Streams and ExecutorService.", "1 week"),
            ("Phase 5: Spring Boot", ["Dependency Injection & REST Controllers", "Spring Data JPA & Validation", "JWT Security & Testing"], "Build a multi-endpoint Spring Boot REST service.", "2 weeks"),
            ("Phase 6: Coding and Aptitude", ["Timed Coding Assessments", "Quantitative & Logical Reasoning", "Verbal & Analytical Puzzles"], "Complete 1 timed 30-min aptitude + coding drill daily.", "1 week"),
            ("Phase 7: Technical Interview Preparation", technical_topics[:3] or ["System Design Basics", "Core CS & DBMS", "Java Deep Dive"], "Review 10 architecture & language interview questions daily.", "1 week"),
            ("Phase 8: Mock Interviews", ["Live Coding Walkthrough", "Project Architecture Defense", "HR & Behavioral Communication"], "Run 2 timed mock interviews and log weak-area revisions.", "1 week"),
        ]
    elif any(k in lowered or k in cat_lower for k in ("embedded", "vlsi", "fpga", "firmware", "iot", "telecom", "hardware")):
        core_specs = [
            ("Phase 1: Low-Level Programming & Digital Logic", [focus_missing[0], "Digital Electronics & Bitwise Ops", "Pointers & Memory Safety"], "Practice bare-metal C/Verilog logic drills for 60 mins daily.", "1 week"),
            ("Phase 2: Hardware Architecture & Tooling", [focus_missing[1] if len(focus_missing) > 1 else "Microcontrollers & Peripherals", "Register Map & Datasheets"], "Study MCU/RTL datasheet blocks and write driver stubs.", "2 weeks"),
            ("Phase 3: Protocols & Real-Time Concepts", [focus_missing[2] if len(focus_missing) > 2 else "UART, SPI & I2C", "Interrupts, Timers & RTOS Basics"], "Implement and trace peripheral or timing-critical modules.", "1 week"),
            ("Phase 4: Domain Core & Signal Verification", technical_topics[:3] or ["Timing Analysis", "Board Bring-Up & Debugging"], f"Run targeted hardware/simulation exercises for {role_title}.", "2 weeks"),
            ("Phase 5: Capstone Prototype Build", ["End-to-End Firmware / RTL Integration", "Validation Testbench", "Documentation"], f"Build and verify 1 practical portfolio project for {role_title}.", "2 weeks"),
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
            ("Phase 5: Applied Engineering Project", ["System Sizing & Bill of Materials", "Simulation Verification", "Technical Report"], f"Complete 1 documented engineering design project for {role_title}.", "2 weeks"),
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
            ("Phase 5: Portfolio Engineering Project", ["Full Drawing / Design Package", "Calculation Sheet", "Execution Plan"], f"Deliver 1 end-to-end engineering portfolio artifact for {role_title}.", "2 weeks"),
            ("Phase 6: Technical & Aptitude Drills", ["Core Branch Technical MCQs", "Numerical & Spatial Reasoning"], "Complete daily domain MCQ + quantitative sets.", "1 week"),
            ("Phase 7: Technical Interview Preparation", technical_topics[1:4] or ["Case Study Walkthrough", "Field / Shop-Floor Scenarios"], "Review 10 core engineering interview scenarios daily.", "1 week"),
            ("Phase 8: Mock Interviews", ["Portfolio Drawing Review", "Behavioral STAR Stories"], "Run 2 full technical + HR mock sessions.", "1 week"),
        ]
    elif any(k in lowered or k in cat_lower for k in ("data", "analyst", "scientist", "machine learning", "ai", "nlp", "computer vision")):
        core_specs = [
            ("Phase 1: Data & Analytical Foundations", [focus_missing[0], "Python / SQL Essentials", "Probability & Descriptive Stats"], "Solve daily Python & SQL analytical exercises (60 mins).", "1 week"),
            ("Phase 2: Data Manipulation & Querying", [focus_missing[1] if len(focus_missing) > 1 else "Pandas / SQL Joins & Aggregations", "Data Cleaning & Validation"], "Clean and query a multi-table dataset daily.", "2 weeks"),
            ("Phase 3: Visualization & Modeling", [focus_missing[2] if len(focus_missing) > 2 else "BI Dashboards / ML Algorithms", "Feature Engineering & Metrics"], "Build charts or baseline models and evaluate metrics.", "1 week"),
            ("Phase 4: Applied Domain Specialization", technical_topics[:3] or ["Experimentation & Evaluation", "Model / Pipeline Deployment"], f"Complete applied analytical labs for {role_title}.", "2 weeks"),
            ("Phase 5: End-to-End Portfolio Project", ["Problem Framing & Clean Pipeline", "Visual Story / Model Card", "Reproducible Repo"], f"Publish 1 end-to-end portfolio case study for {role_title}.", "2 weeks"),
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
            ("Phase 5: Portfolio Project Build", ["End-to-End Architecture", "Automated Verification", "Documentation"], f"Build and test 1 portfolio project for {role_title}.", "2 weeks"),
            ("Phase 6: Coding and Aptitude", ["Timed Assessments", "Quantitative & Analytical Drills"], "Complete daily timed quizzes and aptitude sets.", "1 week"),
            ("Phase 7: Technical Interview Preparation", technical_topics[2:5] or ["Trade-off Explanations", "Debugging Scenarios"], "Practice articulating design choices step-by-step.", "1 week"),
            ("Phase 8: Mock Interviews", ["Technical Mock Session", "Behavioral STAR Stories"], "Run 2 full mock sessions and close remaining gaps.", "1 week"),
        ]

    phases = []
    for idx, (name, topics, task, duration) in enumerate(core_specs, start=1):
        # Prioritize phases covering missing skills higher
        hits_missing = any(m.lower() in name.lower() or any(m.lower() in t.lower() for t in topics) for m in missing_skills)
        phases.append(
            {
                "phase_number": idx,
                "phase_name": name,
                "learning_topics": topics,
                "daily_task": task,
                "estimated_duration": duration,
                "priority": "critical" if hits_missing and missing_skills else ("high" if idx <= 5 else "medium"),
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
            ("Week 4: File Handling and Libraries", ["File I/O, JSON/CSV & Virtualenvs", "Standard Library & Pytest Basics"], "Write a file parser plus automated pytest suite.", "1 week"),
            ("Week 5: Practical Exercises", ["End-to-End CLI or FastAPI Mini App", "Clean Refactoring"], "Build a tested practical Python mini-project.", "1 week"),
            ("Week 6: Assessment and Revision", ["Timed Python Quiz & Mock Assessment", "Weak-Topic Review"], "Complete final skill assessment and review weak areas.", "1 week"),
        ]
    else:
        specs = [
            (f"Week 1: {skill_name} Fundamentals", [f"{skill_name} Setup & Core Syntax", "Core Primitives & Flow"], f"Practice foundational {skill_name} exercises 45 mins/day.", "1 week"),
            (f"Week 2: Core Structures & Modularity", [f"{skill_name} Reusable Modules", "Core Collections & Patterns"], f"Implement 3 modular {skill_name} tasks.", "1 week"),
            (f"Week 3: Intermediate Concepts & Error Handling", ["Error Boundaries", "Validation & Clean State"], f"Refactor earlier {skill_name} exercises with robust error handling.", "1 week"),
            (f"Week 4: Applied Integration & Tooling", ["Ecosystem Libraries", "Persistence / API Integration"], f"Integrate {skill_name} with a real workflow or storage layer.", "1 week"),
            (f"Week 5: Practical Exercises", ["Hands-on Mini Project", "Automated Tests"], f"Deliver a working mini-project in {skill_name}.", "1 week"),
            (f"Week 6: Assessment and Revision", ["Timed Assessment", "Weak-Topic Consolidation"], f"Take a {skill_name} assessment and close weak topics.", "1 week"),
        ]

    return [
        {
            "phase_number": idx,
            "phase_name": name,
            "learning_topics": topics,
            "daily_task": task,
            "estimated_duration": duration,
            "priority": "high" if current_level < 3 or idx <= 3 else "medium",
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


def run_roadmap_generation_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    roadmap_type: str = "job_preparation",
    target: str | None = None,
    start_date: date | None = None,
    duration_weeks: int = 8,
    use_llm: bool = True,
) -> dict[str, Any]:
    """Generate and persist a personalized Job Preparation or Skill Development roadmap."""
    start = start_date or date.today()
    target_end = start + timedelta(weeks=duration_weeks)

    if roadmap_type == "skill_development":
        resolved_target = (target or "Python").strip()
        cur_level = int(student_ctx.get("skill_level_map", {}).get(resolved_target.lower(), 0))
        if use_llm:
            llm_out, mode, run_id = invoke_structured_llm(
                system_prompt=(
                    "You are the CareerPilot Skill Development Roadmap Agent. Create a structured week-by-week "
                    "skill roadmap customized to the student's current level."
                ),
                user_prompt=(
                    f"Skill: {resolved_target} | Student Current Level: {cur_level}/5\n"
                    f"Student Academic Info: {student_ctx.get('academic')}\n"
                    f"Duration: {min(duration_weeks, 8)} weeks\n"
                    "Return title and 6 sequential week phases (phase_name, learning_topics, daily_task, estimated_duration, priority)."
                ),
                schema_model=_LLMRoadmapSpec,
                run_name="skill_roadmap_agent",
            )
        else:
            llm_out, mode, run_id = None, "structured_fallback", None
        if llm_out is not None:
            title = llm_out.title
            phases_spec = [
                {
                    "phase_number": idx,
                    "phase_name": p.phase_name,
                    "learning_topics": p.learning_topics,
                    "daily_task": p.daily_task,
                    "estimated_duration": p.estimated_duration,
                    "priority": p.priority,
                }
                for idx, p in enumerate(llm_out.phases, start=1)
            ]
        else:
            title = f"{resolved_target} Skill Development Roadmap"
            phases_spec = _skill_weeks_template(resolved_target, cur_level)
    else:
        desired_target = (target or student_ctx.get("target_job_role") or "").strip()
        all_roles = db.query(JobRole).all()
        matched_role = None
        if desired_target:
            low = desired_target.lower()
            matched_role = next((r for r in all_roles if r.title.lower() == low), None)
            if not matched_role:
                matched_role = next(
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
            gap_analysis = run_skill_analysis_agent(
                db, user, student_ctx, target_role=role.title, job_role_id=role.id, use_llm=use_llm
            )
            missing_skills = gap_analysis["missing_skills"] + gap_analysis["skills_needing_improvement"]
        else:
            resolved_target = desired_target
            role_category = desired_target
            tech_topics = [
                f"{resolved_target} Architecture & Core Principles",
                "Problem Solving & Tooling",
                "System Design & Testing",
            ]
            missing_skills = [resolved_target, "Core Fundamentals", "Applied Project Practice"]

        if use_llm:
            llm_out, mode, run_id = invoke_structured_llm(
                system_prompt=(
                    "You are the CareerPilot Job Preparation Roadmap Agent. Build a personalized phased "
                    "job preparation roadmap prioritized around the student's identified skill gaps."
                ),
                user_prompt=(
                    f"Target Job: {resolved_target}\n"
                    f"Career Goal: {student_ctx.get('academic', {}).get('career_goal')}\n"
                    f"Existing Skills: {student_ctx.get('skills', [])}\n"
                    f"Missing / Gap Skills: {missing_skills}\n"
                    f"Technical Topics: {tech_topics}\n"
                    "Return title and 6-8 sequential phases (phase_name, learning_topics, daily_task, estimated_duration, priority)."
                ),
                schema_model=_LLMRoadmapSpec,
                run_name="job_roadmap_agent",
            )
        else:
            llm_out, mode, run_id = None, "structured_fallback", None
        if llm_out is not None:
            title = llm_out.title
            phases_spec = [
                {
                    "phase_number": idx,
                    "phase_name": p.phase_name,
                    "learning_topics": p.learning_topics,
                    "daily_task": p.daily_task,
                    "estimated_duration": p.estimated_duration,
                    "priority": p.priority,
                }
                for idx, p in enumerate(llm_out.phases, start=1)
            ]
        else:
            title = f"{resolved_target} Job Preparation Roadmap"
            phases_spec = _job_phases_template(
                resolved_target,
                missing_skills,
                tech_topics,
                category=role_category,
            )

    roadmap = LearningRoadmap(
        user_id=user.id,
        roadmap_type=roadmap_type,
        target_job_or_skill=resolved_target,
        title=title,
        learning_phase=phases_spec[0]["phase_name"],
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
            phase_name=p_spec["phase_name"],
            learning_topics_json=json.dumps(p_spec["learning_topics"]),
            estimated_duration=p_spec["estimated_duration"],
            priority=p_spec["priority"],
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
                    title=f"{topic}",
                    learning_topic=topic,
                    daily_task_description=p_spec["daily_task"],
                    estimated_duration="45 mins/day",
                    priority=p_spec["priority"],
                    completion_status="pending",
                    completed=False,
                    due_date=start + timedelta(days=seq * 2),
                )
            )
            seq += 1

    db.commit()
    db.refresh(roadmap)
    serialized = serialize_learning_roadmap(roadmap)
    serialized["execution_mode"] = mode
    serialized["langsmith_run_id"] = run_id
    return serialized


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
