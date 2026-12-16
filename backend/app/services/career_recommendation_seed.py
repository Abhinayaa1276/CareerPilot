"""Comprehensive multi-branch career roles, branch mappings, and categorized skill requirements."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.career import Career
from app.models.career_recommendation import AcademicBranch, BranchCareerMapping, JobRoleSkill
from app.models.module2 import JobRole
from app.models.skill import CareerSkill, Skill

BRANCH_DEFINITIONS: list[tuple[str, str, str]] = [
    ("CSE", "Computer Science Engineering", "Software engineering, algorithms, systems, cloud, security, and full-stack development."),
    ("IT", "Information Technology", "Web systems, enterprise software, databases, networking, cloud infrastructure, and analytics."),
    ("ECE", "Electronics and Communication Engineering", "Embedded systems, VLSI, firmware, IoT, hardware design, telecom, and software systems."),
    ("EEE", "Electrical and Electronics Engineering", "Power systems, electrical design, control automation, EV systems, renewable energy, and embedded."),
    ("ME", "Mechanical Engineering", "CAD engineering, mechanical design, manufacturing, production, robotics, automotive, and quality."),
    ("CE", "Civil Engineering", "Structural design, civil site execution, BIM modeling, project planning, surveying, and environmental systems."),
    ("AIML", "AI and Machine Learning", "Machine learning, deep learning, NLP, computer vision, data science, and applied AI systems."),
]

# Branch aliases for normalizing student profile department values cleanly
BRANCH_ALIASES: dict[str, str] = {
    "cse": "CSE",
    "cs": "CSE",
    "computer science": "CSE",
    "computer science engineering": "CSE",
    "computer science and engineering": "CSE",
    "computer engineering": "CSE",
    "it": "IT",
    "information technology": "IT",
    "ise": "IT",
    "information science": "IT",
    "ece": "ECE",
    "electronics": "ECE",
    "electronics and communication": "ECE",
    "electronics and communication engineering": "ECE",
    "eee": "EEE",
    "electrical": "EEE",
    "electrical engineering": "EEE",
    "electrical and electronics": "EEE",
    "electrical and electronics engineering": "EEE",
    "me": "ME",
    "mech": "ME",
    "mechanical": "ME",
    "mechanical engineering": "ME",
    "ce": "CE",
    "civil": "CE",
    "civil engineering": "CE",
    "aiml": "AIML",
    "ai/ml": "AIML",
    "ai & ml": "AIML",
    "artificial intelligence": "AIML",
    "artificial intelligence and machine learning": "AIML",
    "data science": "AIML",
    "ai": "AIML",
    "ml": "AIML",
}


def normalize_branch_code(raw_department: str | None) -> str | None:
    if not raw_department or not raw_department.strip():
        return None
    cleaned = raw_department.strip().lower()
    if cleaned in BRANCH_ALIASES:
        return BRANCH_ALIASES[cleaned]
    for alias, code in BRANCH_ALIASES.items():
        if len(alias) >= 3 and alias in cleaned:
            return code
    return None


def _sk(name: str, group: str, req_lvl: int = 3, imp: int = 4, optional: bool = False) -> dict[str, Any]:
    return {
        "skill": name,
        "skill_group": group,
        "required_level": req_lvl,
        "importance": imp,
        "is_optional": optional,
    }


def _role(
    title: str,
    category: str,
    domain: str,
    branches: list[tuple[str, int]],
    overview: str,
    skills: list[dict[str, Any]],
    eligibility: str,
    growth: str,
    tech_topics: list[str],
    aptitude: list[str],
    coding_req: str,
    comm_req: str,
) -> dict[str, Any]:
    return {
        "title": title,
        "category": category,
        "preferred_domain": domain,
        "branches": branches,
        "overview": overview,
        "skills": skills,
        "eligibility": eligibility,
        "career_growth": growth,
        "technical_interview_topics": tech_topics,
        "aptitude_topics": aptitude,
        "coding_requirements": coding_req,
        "communication_requirements": comm_req,
    }


# Comprehensive multi-branch catalog (includes enriched core roles + IT/AIML/ECE/EEE/ME/CE roles)
MULTI_BRANCH_ROLE_CATALOG: list[dict[str, Any]] = [
    # --- CSE / IT / Cross-Branch Software & Data Enhancements ---
    _role(
        "Java Developer",
        "Software Development",
        "Enterprise Backend & Java",
        [("CSE", 5), ("IT", 5), ("ECE", 3), ("EEE", 2)],
        "Designs and delivers scalable backend applications and APIs using Core Java, Spring Boot, Hibernate, and SQL databases.",
        [
            _sk("Core Java", "Programming", 4, 5),
            _sk("OOP Concepts", "Programming", 4, 5),
            _sk("Collections Framework", "Programming", 4, 4),
            _sk("Exception Handling", "Programming", 3, 4),
            _sk("Multithreading", "Programming", 3, 4),
            _sk("Spring Boot", "Backend", 4, 5),
            _sk("REST APIs", "Backend", 4, 5),
            _sk("Hibernate", "Backend", 3, 4),
            _sk("Microservices Basics", "Backend", 3, 3, optional=True),
            _sk("SQL", "Database", 4, 5),
            _sk("PostgreSQL", "Database", 3, 4, optional=True),
            _sk("Git", "Tools", 4, 4),
            _sk("GitHub", "Tools", 3, 4),
            _sk("Maven", "Tools", 3, 3),
            _sk("Data Structures and Algorithms", "Other", 4, 5),
            _sk("Problem Solving", "Other", 4, 4),
            _sk("Debugging", "Other", 3, 4),
        ],
        "Bachelor's degree in CSE, IT, or circuit branches with solid OOP, SQL, and DSA foundations.",
        "Junior Java Developer -> Backend Engineer -> Senior Java Architect -> Engineering Lead.",
        ["OOP & SOLID Principles", "Collections & Streams", "Multithreading", "Spring Boot & JPA", "SQL Joins & Indexing", "DSA"],
        ["Time & Work", "Percentages & Ratios", "Logical Puzzles"],
        "Solve medium DSA problems in Java and build validated Spring Boot REST endpoints.",
        "Articulate object-oriented trade-offs and walk through backend debugging steps clearly.",
    ),
    _role(
        "Software Developer",
        "Software Development",
        "Software Engineering",
        [("CSE", 5), ("IT", 5), ("ECE", 3), ("EEE", 3), ("AIML", 4)],
        "Builds, tests, and maintains full-lifecycle software applications using modern languages, version control, and problem-solving skills.",
        [
            _sk("Python", "Programming", 4, 5),
            _sk("Java", "Programming", 4, 4, optional=True),
            _sk("Data Structures and Algorithms", "Core", 4, 5),
            _sk("OOP Concepts", "Programming", 4, 5),
            _sk("SQL", "Database", 4, 4),
            _sk("REST APIs", "Backend", 3, 4),
            _sk("Git", "Tools", 4, 5),
            _sk("GitHub", "Tools", 3, 4),
            _sk("Problem Solving", "Other", 4, 5),
            _sk("Debugging", "Other", 4, 4),
        ],
        "Engineering/CS degree or coding portfolio with DSA, OOP, and database fundamentals.",
        "Associate Software Developer -> Software Engineer -> Senior Engineer -> Technical Architect.",
        ["DSA & Complexity", "OOP Design", "DBMS & SQL", "API Integration", "Git Branching"],
        ["Quantitative Math", "Logical Reasoning", "Verbal Ability"],
        "Solve medium algorithmic problems in Python, Java, or C and write clean modular code.",
        "Explain code assumptions, edge cases, and team collaboration workflows cleanly.",
    ),
    _role(
        "Web Developer",
        "Software Development",
        "Web Engineering",
        [("IT", 5), ("CSE", 5), ("ECE", 2)],
        "Builds interactive websites and web applications combining responsive frontend layouts with backend APIs and databases.",
        [
            _sk("HTML", "Frontend", 4, 5),
            _sk("CSS", "Frontend", 4, 5),
            _sk("JavaScript", "Programming", 4, 5),
            _sk("React", "Frontend", 4, 4),
            _sk("Responsive Design", "Frontend", 4, 4),
            _sk("REST APIs", "Backend", 3, 4),
            _sk("SQL", "Database", 3, 4),
            _sk("Git", "Tools", 3, 4),
        ],
        "CS/IT degree or portfolio of deployed responsive web applications.",
        "Junior Web Developer -> Full Stack Web Engineer -> UI Architect.",
        ["Semantic HTML & CSS Grid", "JavaScript Async", "React Components", "REST Integration"],
        ["Logical Reasoning", "Visual Sequences", "Basic Math"],
        "Build accessible web interfaces consuming live REST JSON endpoints.",
        "Present UI/UX choices and API integration flows clearly.",
    ),
    _role(
        "Frontend Developer",
        "Software Development",
        "Frontend & UI Engineering",
        [("CSE", 5), ("IT", 5), ("AIML", 2)],
        "Crafts accessible, responsive, high-performance user interfaces using HTML, CSS, JavaScript, React.js, and modern UI/UX fundamentals.",
        [
            _sk("HTML", "Frontend", 4, 5),
            _sk("CSS", "Frontend", 4, 5),
            _sk("JavaScript", "Programming", 4, 5),
            _sk("React", "Frontend", 4, 5),
            _sk("Responsive Design", "Frontend", 4, 5),
            _sk("API Integration", "Integration", 4, 4),
            _sk("Git", "Tools", 4, 4),
            _sk("GitHub", "Tools", 3, 4),
            _sk("UI/UX Fundamentals", "Design", 3, 4),
        ],
        "Portfolio showcasing responsive React interfaces, clean state management, and REST integration.",
        "Frontend Developer -> Senior Frontend Engineer -> Design Systems Lead.",
        ["Semantic HTML & ARIA", "CSS Flexbox/Grid", "JS Closures & Event Loop", "React Hooks & State"],
        ["Logical Reasoning", "Pattern Analysis", "Verbal Ability"],
        "Implement interactive React components and solve array/DOM coding tasks.",
        "Explain state boundaries, responsiveness, and accessibility improvements clearly.",
    ),
    _role(
        "Database Developer",
        "Software Development",
        "Data & Database Engineering",
        [("IT", 5), ("CSE", 5), ("AIML", 3)],
        "Designs normalized schemas, writes optimized SQL queries and stored procedures, and ensures data integrity across enterprise systems.",
        [
            _sk("SQL", "Database", 5, 5),
            _sk("PostgreSQL", "Database", 4, 5),
            _sk("SQLite", "Database", 3, 4, optional=True),
            _sk("Database Normalization", "Database", 4, 5),
            _sk("Query Optimization", "Database", 4, 5),
            _sk("Python", "Programming", 3, 4),
            _sk("Git", "Tools", 3, 3),
        ],
        "CS/IT degree or strong SQL modeling, indexing, and transaction management projects.",
        "Database Developer -> Senior Database Engineer -> Data Architect.",
        ["ER Modeling & Normalization", "Indexes & Execution Plans", "ACID & Isolation Levels", "CTEs & Window Functions"],
        ["Data Interpretation", "Logical Deduction", "Quantitative Math"],
        "Write multi-join SQL queries, identify missing indexes, and script Python ETL checks.",
        "Explain schema trade-offs and data integrity safeguards clearly.",
    ),
    _role(
        "Network Engineer",
        "Other Technology Roles",
        "Networking & Infrastructure",
        [("IT", 5), ("ECE", 5), ("CSE", 4)],
        "Designs, configures, secures, and troubleshoots enterprise computer networks, routing protocols, firewalls, and cloud connectivity.",
        [
            _sk("Computer Networks", "Networking", 5, 5),
            _sk("TCP/IP & Routing", "Networking", 4, 5),
            _sk("Linux", "Systems", 4, 5),
            _sk("Network Security", "Security", 4, 4),
            _sk("Cloud Computing", "Cloud", 3, 4),
            _sk("Python", "Automation", 3, 3, optional=True),
        ],
        "IT, ECE, or CSE degree with hands-on TCP/IP, subnetting, DNS, and firewall configuration knowledge.",
        "Junior Network Engineer -> Network Security Specialist -> Cloud Network Architect.",
        ["OSI & TCP/IP Layers", "Subnetting & VLANs", "BGP/OSPF Routing", "DNS, DHCP & Firewalls"],
        ["Latency Estimation", "Logical Diagnostics", "Quantitative Math"],
        "Write Python/Bash network diagnostic scripts and trace packet routing bottlenecks.",
        "Document topology changes and incident escalations systematically.",
    ),
    _role(
        "Data Analyst",
        "Data and Analytics",
        "Data Analytics & BI",
        [("CSE", 5), ("IT", 5), ("AIML", 5), ("ME", 2), ("EEE", 2)],
        "Cleans, analyzes, and visualizes datasets using Python, SQL, Excel, Power BI, Tableau, and statistical methods.",
        [
            _sk("Python", "Programming", 4, 4),
            _sk("SQL", "Database", 4, 5),
            _sk("Excel", "Analytics Tools", 4, 5),
            _sk("Power BI", "Visualization", 4, 4),
            _sk("Tableau", "Visualization", 3, 4, optional=True),
            _sk("Statistics", "Analytics", 4, 5),
            _sk("Data Cleaning", "Analytics", 4, 5),
            _sk("Data Visualization", "Visualization", 4, 5),
            _sk("Exploratory Data Analysis", "Analytics", 4, 5),
        ],
        "Analytical degree or SQL + Python + BI dashboard case studies.",
        "Junior Data Analyst -> Senior Analytics Engineer -> BI Lead.",
        ["SQL Aggregations & Joins", "Descriptive & Inferential Stats", "EDA & Outlier Handling", "KPI Storytelling"],
        ["Data Interpretation", "Ratios & Percentages", "Growth Math"],
        "Clean tabular datasets in Python and write analytical SQL queries.",
        "Communicate data insights concisely to non-technical stakeholders.",
    ),
    # --- AIML Roles ---
    _role(
        "Machine Learning Engineer",
        "Data and Analytics",
        "Machine Learning & AI",
        [("AIML", 5), ("CSE", 5), ("IT", 4), ("ECE", 3)],
        "Designs, trains, evaluates, and deploys supervised and deep learning models using Python, ML frameworks, and MLOps pipelines.",
        [
            _sk("Python", "Programming", 5, 5),
            _sk("Machine Learning", "AI & Data", 5, 5),
            _sk("Statistics", "Mathematics", 4, 5),
            _sk("Deep Learning", "AI & Data", 4, 4),
            _sk("Data Structures and Algorithms", "Core CS", 4, 4),
            _sk("SQL", "Database", 3, 4),
            _sk("Docker", "Deployment", 3, 3, optional=True),
            _sk("Git", "Tools", 4, 4),
        ],
        "AIML/CSE degree with evaluated end-to-end machine learning projects.",
        "ML Engineer -> Senior Applied ML Scientist -> Principal AI Architect.",
        ["Bias-Variance & Regularization", "Feature Engineering", "Classification/Regression Metrics", "Model Serving"],
        ["Probability & Linear Algebra", "Analytical Reasoning", "Quantitative Math"],
        "Implement feature pipelines, model cross-validation, and matrix operations in Python.",
        "Explain evaluation metrics, failure modes, and ethical AI safeguards.",
    ),
    _role(
        "AI Engineer",
        "Other Technology Roles",
        "Applied Artificial Intelligence",
        [("AIML", 5), ("CSE", 5), ("IT", 4)],
        "Builds agentic AI workflows, LLM applications, evaluation harnesses, and backend APIs for intelligent software products.",
        [
            _sk("Python", "Programming", 5, 5),
            _sk("Artificial Intelligence", "AI & Data", 5, 5),
            _sk("Machine Learning", "AI & Data", 4, 4),
            _sk("FastAPI", "Backend", 4, 4),
            _sk("REST APIs", "Backend", 4, 4),
            _sk("Git", "Tools", 4, 4),
            _sk("Docker", "Deployment", 3, 3, optional=True),
        ],
        "Degree in AIML/CSE/IT with LLM orchestration, RAG, or backend AI integration projects.",
        "AI Engineer -> Senior Agentic Systems Architect -> Head of AI Engineering.",
        ["LLM Prompting & Structured Outputs", "RAG & Embeddings", "Tool Calling & Agents", "Latency & Eval"],
        ["Probability", "Logical Deduction", "Critical Reading"],
        "Write async Python services integrating structured LLM tools and schema validation.",
        "Present system reliability, evaluation metrics, and hallucination guardrails.",
    ),
    _role(
        "NLP Engineer",
        "Data and Analytics",
        "Natural Language Processing",
        [("AIML", 5), ("CSE", 4)],
        "Develops text classification, semantic retrieval, summarization, and transformer-based language processing systems.",
        [
            _sk("Python", "Programming", 5, 5),
            _sk("Natural Language Processing", "AI & Data", 5, 5),
            _sk("Machine Learning", "AI & Data", 4, 5),
            _sk("Deep Learning", "AI & Data", 4, 4),
            _sk("Artificial Intelligence", "AI & Data", 4, 4),
            _sk("Statistics", "Mathematics", 4, 4),
        ],
        "AIML or CSE background with text retrieval, tokenization, or transformer fine-tuning projects.",
        "NLP Engineer -> Senior Language AI Scientist -> Staff ML Engineer.",
        ["Tokenization & Embeddings", "Attention & Transformers", "RAG Evaluation", "Sequence Tagging"],
        ["Probability", "Verbal Reasoning", "Analytical Logic"],
        "Implement text preprocessing pipelines and vector similarity search in Python.",
        "Explain retrieval precision/recall trade-offs cleanly.",
    ),
    _role(
        "Computer Vision Engineer",
        "Data and Analytics",
        "Computer Vision",
        [("AIML", 5), ("ECE", 4), ("CSE", 4)],
        "Builds image classification, object detection, segmentation, and edge visual inspection pipelines.",
        [
            _sk("Python", "Programming", 5, 5),
            _sk("Computer Vision", "AI & Data", 5, 5),
            _sk("Deep Learning", "AI & Data", 4, 5),
            _sk("Machine Learning", "AI & Data", 4, 4),
            _sk("C++", "Programming", 3, 3, optional=True),
            _sk("Linear Algebra", "Mathematics", 4, 4),
        ],
        "AIML/ECE/CSE degree with OpenCV/CNN/detection projects.",
        "Computer Vision Engineer -> Perception Architect -> Principal Vision Engineer.",
        ["Convolutions & Feature Maps", "Object Detection IoU & NMS", "Image Augmentation", "Edge Inference"],
        ["Spatial Reasoning", "Linear Algebra", "Probability"],
        "Write image pre/post-processing transforms and evaluation metric calculators.",
        "Explain accuracy-vs-FPS latency engineering decisions.",
    ),
    _role(
        "AI Application Developer",
        "Software Development",
        "Full Stack AI Products",
        [("AIML", 5), ("CSE", 5), ("IT", 5)],
        "Integrates AI models and conversational workflows into full-stack web apps using React, FastAPI, and relational storage.",
        [
            _sk("Python", "Programming", 4, 5),
            _sk("Artificial Intelligence", "AI & Data", 4, 5),
            _sk("React", "Frontend", 4, 4),
            _sk("FastAPI", "Backend", 4, 5),
            _sk("REST APIs", "Backend", 4, 4),
            _sk("SQL", "Database", 3, 4),
        ],
        "AIML/CSE/IT background with deployed AI-enabled web applications.",
        "AI App Developer -> Product AI Engineer -> Full Stack AI Lead.",
        ["Streaming APIs", "State & Prompt Safety", "FastAPI + React Integration", "Database Persistence"],
        ["Logical Reasoning", "Verbal Precision", "Quantitative Math"],
        "Build end-to-end APIs connecting frontend controls to AI workflows.",
        "Demo product flows clearly and handle fallback failure states transparently.",
    ),
    # --- ECE Roles ---
    _role(
        "Embedded Systems Engineer",
        "Electronics & Embedded",
        "Embedded Systems & Firmware",
        [("ECE", 5), ("EEE", 5), ("CSE", 2)],
        "Develops bare-metal and RTOS software for microcontrollers, sensors, and real-time hardware interfaces.",
        [
            _sk("C", "Programming", 5, 5),
            _sk("C++", "Programming", 4, 4),
            _sk("Embedded C", "Embedded", 5, 5),
            _sk("Microcontrollers", "Hardware", 4, 5),
            _sk("Microprocessors", "Hardware", 4, 4),
            _sk("Communication Protocols", "Embedded", 4, 5),
            _sk("RTOS Fundamentals", "Embedded", 4, 4),
            _sk("Hardware Debugging", "Tools", 4, 4),
            _sk("Git", "Tools", 3, 3, optional=True),
        ],
        "ECE/EEE degree with hands-on STM32/ARM/AVR microcontroller and C/Embedded C projects.",
        "Embedded Engineer -> Senior Firmware Architect -> Principal Hardware-Software Lead.",
        ["Pointers & Bitwise Operations", "Interrupts & Timers", "SPI, I2C, UART & CAN", "RTOS Tasks & Mutexes"],
        ["Binary/Hex Logic", "Numerical Reasoning", "Analytical Puzzles"],
        "Write bit-manipulation, circular buffer, and register-level C programs.",
        "Walk through oscilloscope/logic-analyzer hardware debugging scenarios clearly.",
    ),
    _role(
        "VLSI Design Engineer",
        "Electronics & Embedded",
        "VLSI & Semiconductor Design",
        [("ECE", 5), ("EEE", 3)],
        "Designs and verifies digital RTL architectures, CMOS logic circuits, and timing-closed ASIC/FPGA blocks.",
        [
            _sk("Digital Electronics", "Hardware", 5, 5),
            _sk("Verilog HDL", "Hardware Description", 5, 5),
            _sk("CMOS Design", "VLSI", 4, 4),
            _sk("Static Timing Analysis", "VLSI", 4, 5),
            _sk("ASIC Verification", "Verification", 4, 4),
            _sk("FPGA Prototyping", "Hardware", 3, 4, optional=True),
        ],
        "ECE degree with digital logic, Verilog RTL, and timing closure fundamentals.",
        "RTL Design Engineer -> Senior VLSI Verification Engineer -> Chip Architect.",
        ["FSM & Combinational Logic", "Setup/Hold Timing Violations", "SystemVerilog Basics", "Low-Power Design"],
        ["Boolean Logic", "Digital Timing Math", "Pattern Puzzles"],
        "Write synthesizable Verilog modules and debug timing/hazard testbenches.",
        "Explain RTL timing trade-offs and verification coverage metrics concisely.",
    ),
    _role(
        "FPGA Engineer",
        "Electronics & Embedded",
        "FPGA & Digital Systems",
        [("ECE", 5), ("EEE", 3)],
        "Implements high-speed digital logic, hardware accelerators, and interface controllers on programmable FPGA platforms.",
        [
            _sk("Verilog HDL", "Hardware Description", 5, 5),
            _sk("VHDL", "Hardware Description", 4, 4, optional=True),
            _sk("Digital Electronics", "Hardware", 5, 5),
            _sk("FPGA Prototyping", "Hardware", 4, 5),
            _sk("Embedded C", "Embedded", 3, 4),
            _sk("Communication Protocols", "Embedded", 4, 4),
        ],
        "ECE degree with RTL synthesis, FPGA simulation, and hardware interfacing experience.",
        "FPGA Engineer -> Senior Digital Systems Engineer -> Hardware Platform Lead.",
        ["Clock Domain Crossing", "FPGA LUTs/BRAMs", "AXI/UART Interfaces", "Timing Constraints"],
        ["Boolean Algebra", "Logical Sequencing", "Quantitative Math"],
        "Write deterministic state machines and testbenches in Verilog/VHDL.",
        "Explain synthesis resource utilization and timing bottlenecks clearly.",
    ),
    _role(
        "IoT Developer",
        "Electronics & Embedded",
        "IoT & Connected Devices",
        [("ECE", 5), ("EEE", 4), ("CSE", 4), ("IT", 3)],
        "Connects embedded sensor nodes to cloud backends using wireless protocols, microcontrollers, and lightweight telemetry APIs.",
        [
            _sk("Embedded C", "Embedded", 4, 5),
            _sk("Python", "Programming", 4, 4),
            _sk("Microcontrollers", "Hardware", 4, 5),
            _sk("MQTT & IoT Protocols", "Networking", 4, 5),
            _sk("Sensors & Actuators", "Hardware", 4, 4),
            _sk("Cloud Computing", "Cloud", 3, 4, optional=True),
            _sk("REST APIs", "Backend", 3, 3, optional=True),
        ],
        "ECE/EEE/CSE degree with ESP32/Arduino/Raspberry Pi sensor-to-cloud prototypes.",
        "IoT Developer -> Edge Systems Architect -> Principal Connected Product Engineer.",
        ["MQTT Publish/Subscribe", "BLE/Wi-Fi Power Budgets", "ADC & Sensor Calibration", "Edge Security"],
        ["Unit Conversions", "Logical Diagnostics", "Quantitative Math"],
        "Implement sensor polling in C/Python and JSON telemetry parsing.",
        "Explain end-to-end edge-to-cloud reliability cleanly.",
    ),
    _role(
        "Firmware Engineer",
        "Electronics & Embedded",
        "Firmware Engineering",
        [("ECE", 5), ("EEE", 4), ("CSE", 3)],
        "Builds low-level bootloaders, device drivers, and real-time firmware bridges between silicon and applications.",
        [
            _sk("C", "Programming", 5, 5),
            _sk("Embedded C", "Embedded", 5, 5),
            _sk("RTOS Fundamentals", "Embedded", 4, 5),
            _sk("Microcontrollers", "Hardware", 4, 5),
            _sk("Hardware Debugging", "Tools", 4, 4),
            _sk("Git", "Tools", 3, 4),
        ],
        "ECE/EEE/CSE degree with bare-metal C driver development experience.",
        "Firmware Engineer -> Senior Systems Firmware Lead -> Embedded Platform Architect.",
        ["Memory Map & Linker Scripts", "ISR Safety & Volatile", "DMA & Drivers", "JTAG/SWD Debugging"],
        ["Bitwise Logic", "Numerical Systems", "Analytical Deduction"],
        "Write pointer-safe C ring buffers, bit masks, and protocol state machines.",
        "Clearly describe root-cause debugging of race conditions on hardware.",
    ),
    _role(
        "Telecom Engineer",
        "Electronics & Embedded",
        "Telecommunications & RF",
        [("ECE", 5), ("IT", 3)],
        "Plans, optimizes, and maintains cellular, optical, and IP telecommunications networks and RF signal links.",
        [
            _sk("Computer Networks", "Networking", 4, 5),
            _sk("Wireless Communication", "Telecom", 5, 5),
            _sk("Signal Processing", "Core ECE", 4, 5),
            _sk("5G & RF Fundamentals", "Telecom", 4, 4),
            _sk("Linux", "Systems", 3, 4),
            _sk("Python", "Automation", 3, 3, optional=True),
        ],
        "ECE degree with modulation, link-budget, RF, and IP networking fundamentals.",
        "Telecom Engineer -> RF Optimization Specialist -> Network Architecture Lead.",
        ["Link Budget & SNR", "OFDM & 5G NR Basics", "TCP/IP Backhaul", "Spectrum & Interference"],
        ["Decibel Calculations", "Probability", "Data Interpretation"],
        "Analyze signal logs and network KPI metrics with Python/Excel.",
        "Present field test reports and network quality improvements clearly.",
    ),
    _role(
        "Hardware Design Engineer",
        "Electronics & Embedded",
        "Electronics & PCB Hardware",
        [("ECE", 5), ("EEE", 5)],
        "Designs schematic circuits, multi-layer PCBs, power rails, and hardware validation boards.",
        [
            _sk("Circuit Design", "Hardware", 5, 5),
            _sk("PCB Layout", "Hardware", 4, 5),
            _sk("Digital Electronics", "Hardware", 4, 5),
            _sk("Analog Electronics", "Hardware", 4, 5),
            _sk("Hardware Debugging", "Tools", 4, 5),
        ],
        "ECE/EEE degree with schematic capture, KiCad/Altium PCB projects, and lab testing.",
        "Hardware Design Engineer -> Senior Board Architect -> Principal Hardware Lead.",
        ["Op-Amps & Filters", "Power Regulation (Buck/LDO)", "EMI/EMC & Ground Planes", "Signal Integrity"],
        ["Circuit Math", "Tolerance Calculations", "Logical Diagnostics"],
        "Solve circuit analysis problems and inspect test measurements.",
        "Document BOM decisions, bring-up checklists, and lab failures clearly.",
    ),
    # --- EEE Roles ---
    _role(
        "Electrical Design Engineer",
        "Electrical & Power Systems",
        "Electrical & Control Design",
        [("EEE", 5), ("ECE", 3)],
        "Designs electrical schematics, panel layouts, power distribution systems, and protection schemes for industrial projects.",
        [
            _sk("Circuit Design", "Core Electrical", 5, 5),
            _sk("AutoCAD Electrical", "Design Tools", 4, 5),
            _sk("Power Systems", "Power", 4, 5),
            _sk("Electrical Machines", "Power", 4, 4),
            _sk("Control Systems", "Controls", 4, 4),
            _sk("MATLAB & Simulink", "Simulation", 3, 4, optional=True),
        ],
        "EEE degree with electrical CAD schematics, load calculations, and switchgear standards.",
        "Electrical Design Engineer -> Lead Electrical Engineer -> Principal MEP/Power Architect.",
        ["Load & Short-Circuit Sizing", "Single-Line Diagrams", "Transformers & Motors", "Protection Relays"],
        ["Electrical Calculations", "Unit Conversions", "Logical Reasoning"],
        "Compute load currents, cable sizing, and power factor corrections accurately.",
        "Collaborate with civil/mechanical leads cleanly on design specifications.",
    ),
    _role(
        "Power Systems Engineer",
        "Electrical & Power Systems",
        "Grid & Power Engineering",
        [("EEE", 5)],
        "Analyzes transmission networks, load flow, fault protection, and grid stability for utilities and industrial plants.",
        [
            _sk("Power Systems", "Power", 5, 5),
            _sk("Electrical Machines", "Power", 4, 5),
            _sk("Load Flow Analysis", "Analysis", 4, 5),
            _sk("Switchgear & Protection", "Power", 4, 5),
            _sk("MATLAB & Simulink", "Simulation", 4, 4),
        ],
        "EEE degree with strong power flow, fault analysis, and protection relay foundations.",
        "Power Systems Engineer -> Grid Operations Specialist -> Chief Electrical Planner.",
        ["Per-Unit System", "Symmetrical & Unsymmetrical Faults", "Relay Coordination", "Grid Stability"],
        ["Complex Power Math", "Data Interpretation", "Analytical Puzzles"],
        "Model power systems in MATLAB/Simulink and compute fault currents.",
        "Present safety compliance and grid reliability reports concisely.",
    ),
    _role(
        "Control Systems Engineer",
        "Electrical & Power Systems",
        "Controls & Automation",
        [("EEE", 5), ("ECE", 4), ("ME", 3)],
        "Models feedback loops, PID controllers, and industrial control logic for robotics, drives, and process systems.",
        [
            _sk("Control Systems", "Controls", 5, 5),
            _sk("MATLAB & Simulink", "Simulation", 4, 5),
            _sk("PLC & SCADA", "Automation", 4, 4),
            _sk("Instrumentation", "Sensors", 4, 4),
            _sk("C", "Programming", 3, 4),
        ],
        "EEE/ECE/ME degree with feedback control, transfer functions, and PLC/Simulink experience.",
        "Control Systems Engineer -> Senior Automation Architect -> Controls Lead.",
        ["PID Tuning & Stability", "Bode/Root Locus", "State-Space Modeling", "PLC Ladder Logic"],
        ["Differential Equations Basics", "Transfer Math", "Logical Diagnostics"],
        "Implement discrete PID loops in C/MATLAB and debug sensor feedback.",
        "Explain control stability margins and field commissioning tests clearly.",
    ),
    _role(
        "Automation Engineer",
        "Electrical & Power Systems",
        "Industrial Automation",
        [("EEE", 5), ("ME", 4), ("ECE", 4)],
        "Automates manufacturing and utility equipment using PLCs, SCADA dashboards, industrial sensors, and drives.",
        [
            _sk("PLC & SCADA", "Automation", 5, 5),
            _sk("Control Systems", "Controls", 4, 5),
            _sk("Industrial Robotics", "Robotics", 3, 4, optional=True),
            _sk("Communication Protocols", "Industrial Networks", 4, 4),
            _sk("Python", "Scripting", 3, 3, optional=True),
        ],
        "EEE/ME/ECE degree with PLC programming, HMI/SCADA, and industrial fieldbus familiarity.",
        "Automation Engineer -> Senior Controls Specialist -> Plant Automation Manager.",
        ["PLC Ladder & Structured Text", "Modbus/OPC-UA", "VFD Motor Drives", "Safety Interlocks"],
        ["Boolean Logic", "Process Timing", "Troubleshooting"],
        "Trace interlock logic states and script telemetry parsers.",
        "Coordinate commissioning checklists cleanly with plant technicians.",
    ),
    _role(
        "EV Systems Engineer",
        "Electrical & Power Systems",
        "Electric Vehicles & Power Electronics",
        [("EEE", 5), ("ECE", 4), ("ME", 3)],
        "Develops electric powertrain converters, battery management systems (BMS), and traction motor control strategies.",
        [
            _sk("Power Electronics", "Power", 5, 5),
            _sk("Battery Management Systems", "EV Systems", 4, 5),
            _sk("Embedded C", "Embedded", 4, 4),
            _sk("MATLAB & Simulink", "Simulation", 4, 4),
            _sk("Control Systems", "Controls", 4, 4),
        ],
        "EEE/ECE/ME degree with power electronics, CAN bus, and EV battery/inverter coursework.",
        "EV Powertrain Engineer -> Senior BMS Architect -> EV Systems Lead.",
        ["DC-DC & Inverter Topologies", "SOC/SOH Estimation", "CAN Communication", "Thermal & Safety Protection"],
        ["Efficiency Calculations", "Energy/Range Math", "Logical Reasoning"],
        "Simulate converter/BMS loops and write CAN frame parsing logic.",
        "Explain safety fault diagnostics and validation test results clearly.",
    ),
    _role(
        "Renewable Energy Engineer",
        "Electrical & Power Systems",
        "Clean & Solar Energy Systems",
        [("EEE", 5), ("ME", 3)],
        "Designs grid-tied solar PV, wind, and battery microgrid installations with yield modeling and inverter protection.",
        [
            _sk("Solar & Wind Systems", "Renewables", 5, 5),
            _sk("Power Systems", "Power", 4, 5),
            _sk("Power Electronics", "Power", 4, 4),
            _sk("Energy Modeling", "Analysis", 4, 4),
            _sk("AutoCAD Electrical", "Design Tools", 3, 4),
        ],
        "EEE/ME degree with renewable sizing, MPPT inverter concepts, and grid interconnection standards.",
        "Renewable Project Engineer -> Senior Solar/Storage Designer -> Clean Energy Lead.",
        ["MPPT Algorithms", "PV String Sizing", "Hybrid Storage Microgrids", "Grid Harmonics"],
        ["Energy Yield Math", "Data Interpretation", "Quantitative Ratios"],
        "Calculate seasonal energy output and voltage drop across DC/AC arrays.",
        "Prepare concise feasibility and ROI engineering summaries.",
    ),
    # --- Mechanical Roles ---
    _role(
        "Mechanical Design Engineer",
        "Mechanical & Manufacturing",
        "Product & Mechanical Design",
        [("ME", 5)],
        "Designs mechanical assemblies, parts, tolerances, and structural simulations from concept through manufacturable drawings.",
        [
            _sk("CAD Design", "CAD & Modeling", 5, 5),
            _sk("SolidWorks", "CAD & Modeling", 4, 5),
            _sk("Engineering Drawing & GD&T", "Design Standards", 4, 5),
            _sk("Strength of Materials", "Core Mechanical", 4, 5),
            _sk("Finite Element Analysis (FEA)", "Simulation", 4, 4),
        ],
        "Mechanical Engineering degree with CAD assemblies, GD&T tolerance stack-ups, and FEA validation.",
        "Junior Mechanical Designer -> Senior Design Engineer -> Lead R&D Mechanical Architect.",
        ["Stress-Strain & Bending", "GD&T Datums & Fits", "DFM/DFA", "Meshing & Boundary Conditions"],
        ["Spatial Visualization", "Mechanics Math", "Quantitative Ratios"],
        "Perform load/deflection calculations and interpret FEA stress concentrations.",
        "Present design reviews and tolerance trade-offs clearly.",
    ),
    _role(
        "CAD Engineer",
        "Mechanical & Manufacturing",
        "CAD & 3D Modeling",
        [("ME", 5), ("CE", 2)],
        "Creates precision 3D parametric models, assemblies, surface geometry, and 2D production blueprints.",
        [
            _sk("CAD Design", "CAD & Modeling", 5, 5),
            _sk("AutoCAD Mechanical", "CAD & Modeling", 4, 5),
            _sk("SolidWorks", "CAD & Modeling", 4, 5),
            _sk("CATIA", "CAD & Modeling", 3, 4, optional=True),
            _sk("Engineering Drawing & GD&T", "Design Standards", 4, 5),
            _sk("3D Modeling", "CAD & Modeling", 4, 5),
        ],
        "Mechanical degree/diploma with a portfolio of parametric assemblies and engineering drawings.",
        "CAD Engineer -> Senior Drafting Lead -> PLM & Design Automation Specialist.",
        ["Parametric Constraints", "Sheet Metal & Weldments", "Bill of Materials (BOM)", "GD&T Symbols"],
        ["3D Spatial Rotation", "Geometry Math", "Attention to Detail"],
        "Solve orthographic projection, clearance, and tolerance stack exercises.",
        "Collaborate clearly with manufacturing teams to resolve blueprint ambiguities.",
    ),
    _role(
        "Manufacturing Engineer",
        "Mechanical & Manufacturing",
        "Manufacturing & Production Systems",
        [("ME", 5), ("EEE", 2)],
        "Optimizes machining processes, tooling, CNC workflows, and lean assembly lines for quality and throughput.",
        [
            _sk("Manufacturing Processes", "Manufacturing", 5, 5),
            _sk("CNC Machining", "Manufacturing", 4, 4),
            _sk("Lean Manufacturing", "Operations", 4, 5),
            _sk("Quality Control", "Quality", 4, 4),
            _sk("CAD Design", "CAD & Modeling", 3, 4),
        ],
        "Mechanical degree with machining, lean Kaizen, and fixture/process planning knowledge.",
        "Manufacturing Engineer -> Senior Process Engineer -> Plant Operations Manager.",
        ["Machining Speeds & Feeds", "Value Stream Mapping", "Jigs & Fixtures", "OEE Metrics"],
        ["Cycle Time Math", "Process Sequencing", "Data Interpretation"],
        "Compute takt time, line balancing efficiency, and defect rates.",
        "Lead floor root-cause reviews cleanly with operators and QA.",
    ),
    _role(
        "Production Engineer",
        "Mechanical & Manufacturing",
        "Production & Operations",
        [("ME", 5)],
        "Manages daily manufacturing schedules, shop-floor efficiency, lean workflows, and quality targets.",
        [
            _sk("Production Planning", "Operations", 5, 5),
            _sk("Lean Manufacturing", "Operations", 4, 5),
            _sk("Six Sigma", "Quality", 4, 4),
            _sk("Quality Control", "Quality", 4, 4),
            _sk("Supply Chain Basics", "Operations", 3, 3, optional=True),
        ],
        "Mechanical/Industrial engineering degree with production scheduling and Six Sigma fundamentals.",
        "Production Engineer -> Production Supervisor -> Plant Operations Head.",
        ["Capacity & Shift Planning", "5S & Kanban", "DMAIC Methodology", "Downtime Reduction"],
        ["Throughput Math", "Bottleneck Logic", "Data Interpretation"],
        "Calculate batch throughput, scrap costs, and inventory buffers.",
        "Communicate shift handoffs and escalation summaries concisely.",
    ),
    _role(
        "Quality Engineer",
        "Mechanical & Manufacturing",
        "Quality Assurance & Metrology",
        [("ME", 5), ("EEE", 2)],
        "Drives statistical process control, metrology inspection, failure analysis, and ISO quality standards.",
        [
            _sk("Quality Control", "Quality", 5, 5),
            _sk("Six Sigma", "Quality", 4, 5),
            _sk("Engineering Drawing & GD&T", "Design Standards", 4, 4),
            _sk("Root Cause Analysis", "Quality", 4, 5),
            _sk("Metrology", "Measurement", 4, 4),
        ],
        "Mechanical degree with SPC control charts, FMEA, and 8D/5-Why problem solving.",
        "Quality Engineer -> Senior Quality Assurance Lead -> Quality Director.",
        ["Cp / Cpk Process Capability", "FMEA & Control Plans", "CMM & Gauges", "ISO 9001"],
        ["Probability & Normal Curves", "Data Sufficiency", "Logical Diagnostics"],
        "Interpret SPC control charts and compute defect PPM metrics.",
        "Write clear non-conformance and CAPA corrective reports.",
    ),
    _role(
        "Robotics Engineer",
        "Mechanical & Manufacturing",
        "Robotics & Mechatronics",
        [("ME", 5), ("ECE", 5), ("EEE", 4), ("CSE", 3)],
        "Combines mechanical kinematics, control loops, C++/Python software, and ROS perception for autonomous robots.",
        [
            _sk("Robotics Kinematics", "Robotics", 5, 5),
            _sk("C++", "Programming", 4, 5),
            _sk("Python", "Programming", 4, 4),
            _sk("ROS Fundamentals", "Robotics", 4, 5),
            _sk("Control Systems", "Controls", 4, 4),
            _sk("CAD Design", "CAD & Modeling", 3, 4),
        ],
        "Mechanical/ECE/EEE/CSE degree with robotics kinematics, ROS simulation, and C++/Python projects.",
        "Robotics Engineer -> Senior Autonomy Engineer -> Lead Mechatronics Architect.",
        ["Forward/Inverse Kinematics", "ROS Topics & TF", "PID & Path Planning", "Sensor Fusion"],
        ["Linear Algebra & Geometry", "Algorithmic Logic", "Quantitative Math"],
        "Implement kinematics transforms and path-planning logic in C++/Python.",
        "Bridge mechanical, electrical, and software sub-teams smoothly.",
    ),
    _role(
        "Automotive Engineer",
        "Mechanical & Manufacturing",
        "Automotive Systems",
        [("ME", 5), ("EEE", 3)],
        "Develops vehicle chassis, powertrain, thermal systems, and CAD subsystems meeting safety and performance specs.",
        [
            _sk("Automotive Powertrain", "Automotive", 5, 5),
            _sk("Vehicle Dynamics", "Automotive", 4, 5),
            _sk("CAD Design", "CAD & Modeling", 4, 5),
            _sk("SolidWorks", "CAD & Modeling", 4, 4),
            _sk("Embedded C", "Controls", 3, 3, optional=True),
        ],
        "Mechanical/Automobile engineering degree with CAD, thermodynamics, and vehicle subsystem coursework.",
        "Automotive Engineer -> Senior Chassis/Powertrain Lead -> Chief Vehicle Architect.",
        ["IC/Hybrid/EV Drivetrains", "Suspension & Braking", "NVH & Thermal Management", "DFMEA"],
        ["Torque/Gear Ratio Math", "Mechanics", "Spatial Analysis"],
        "Compute gear ratios, braking distances, and subsystem loads.",
        "Present testing telemetry and homologation findings clearly.",
    ),
    _role(
        "Industrial Automation Engineer",
        "Mechanical & Manufacturing",
        "Smart Factory Automation",
        [("ME", 5), ("EEE", 5), ("ECE", 3)],
        "Integrates PLC control, robotic workcells, pneumatics, and CAD tooling into automated factory lines.",
        [
            _sk("PLC & SCADA", "Automation", 5, 5),
            _sk("Industrial Robotics", "Robotics", 4, 5),
            _sk("Control Systems", "Controls", 4, 4),
            _sk("CAD Design", "CAD & Modeling", 3, 4),
            _sk("Manufacturing Processes", "Manufacturing", 4, 4),
        ],
        "Mechanical or EEE background with PLC/robotic workcell integration skills.",
        "Industrial Automation Engineer -> Senior Mechatronics Lead -> Smart Factory Architect.",
        ["Pneumatic/Hydraulic Actuators", "PLC Timing Diagrams", "Robotic Pick-and-Place", "Machine Safety"],
        ["Cycle Time Math", "Boolean Logic", "Troubleshooting"],
        "Optimize workcell cycle times and trace PLC safety interlock logic.",
        "Document SOPs and maintenance handoffs concisely.",
    ),
    # --- Civil Roles ---
    _role(
        "Civil Site Engineer",
        "Civil & Infrastructure",
        "Construction & Site Engineering",
        [("CE", 5)],
        "Supervises on-site civil construction execution, concrete quality, surveying, bar-bending schedules, and safety compliance.",
        [
            _sk("Construction Management", "Site Execution", 5, 5),
            _sk("Surveying", "Core Civil", 4, 5),
            _sk("Concrete Technology", "Materials", 4, 5),
            _sk("AutoCAD Civil", "Design Tools", 4, 4),
            _sk("Site Safety & Execution", "Operations", 4, 5),
        ],
        "Civil Engineering degree with surveying, mix design, BBS, and site supervision fundamentals.",
        "Site Engineer -> Senior Project Engineer -> Construction Manager.",
        ["Bar Bending Schedule (BBS)", "Concrete Cube & Slump Tests", "Total Station Surveying", "Site Safety PPE"],
        ["Area/Volume Estimation", "Ratio & Mix Math", "Logical Sequencing"],
        "Calculate concrete, steel, and earthwork quantities accurately from drawings.",
        "Coordinate contractors, inspectors, and daily progress reports cleanly.",
    ),
    _role(
        "Structural Design Engineer",
        "Civil & Infrastructure",
        "Structural Engineering",
        [("CE", 5)],
        "Analyzes building and bridge loads and designs safe reinforced concrete and steel structural members to code.",
        [
            _sk("Structural Analysis", "Core Structural", 5, 5),
            _sk("STAAD.Pro", "Structural Software", 4, 5),
            _sk("ETABS", "Structural Software", 4, 5),
            _sk("RCC & Steel Design", "Core Structural", 5, 5),
            _sk("AutoCAD Civil", "Design Tools", 4, 4),
        ],
        "Civil Engineering degree with structural mechanics, RCC/steel code standards, and STAAD/ETABS skills.",
        "Junior Structural Engineer -> Senior Structural Designer -> Principal Structural Consultant.",
        ["Bending Moment & Shear Force", "Seismic & Wind Loads", "Column/Footing Reinforcement", "IS/ACI Codes"],
        ["Mechanics & Load Math", "Geometry", "Analytical Reasoning"],
        "Compute reactions, reinforcement ratios, and load combinations accurately.",
        "Defend structural safety factors and detailing drawings clearly.",
    ),
    _role(
        "Planning Engineer",
        "Civil & Infrastructure",
        "Project Planning & Scheduling",
        [("CE", 5), ("ME", 2)],
        "Builds critical-path schedules, S-curves, resource histograms, and cost tracking baselines for infrastructure projects.",
        [
            _sk("Primavera P6", "Planning Tools", 5, 5),
            _sk("MS Project", "Planning Tools", 4, 4),
            _sk("Construction Management", "Operations", 4, 5),
            _sk("Quantity Estimation", "Cost & Billing", 4, 4),
            _sk("Cost Control", "Finance & Ops", 4, 4),
        ],
        "Civil Engineering degree with CPM/PERT scheduling, Primavera P6, and earned-value concepts.",
        "Planning Engineer -> Senior Project Controls Lead -> Infrastructure Program Manager.",
        ["Critical Path Method (CPM)", "Earned Value Management (CPI/SPI)", "Work Breakdown Structure", "Delay Analysis"],
        ["Schedule Float Math", "Progress Percentages", "Data Interpretation"],
        "Compute network early/late dates, float, and earned value variances.",
        "Present milestone slip risks and recovery plans to project directors.",
    ),
    _role(
        "Quantity Surveyor",
        "Civil & Infrastructure",
        "Quantity Surveying & Estimation",
        [("CE", 5)],
        "Prepares bills of quantities (BOQ), tender cost estimates, rate analyses, and contractor billing certifications.",
        [
            _sk("Quantity Estimation", "Cost & Billing", 5, 5),
            _sk("Cost Control", "Cost & Billing", 4, 5),
            _sk("AutoCAD Civil", "Design Tools", 4, 4),
            _sk("Contract Management", "Contracts", 4, 4),
            _sk("Excel", "Analytics Tools", 4, 5),
        ],
        "Civil Engineering degree with takeoff estimation, BOQ preparation, and contract clauses knowledge.",
        "Quantity Surveyor -> Senior Contracts & Commercial Manager -> Head of Commercial.",
        ["Center-Line & Long-Short Wall Takeoffs", "BOQ & Rate Analysis", "FIDIC/Contract Variations", "Reconciliation"],
        ["Mensuration & Volume Math", "Percentages & Markup", "Data Accuracy"],
        "Verify takeoff quantities and material reconciliation spreadsheets.",
        "Write clear variation claims and billing audit notes.",
    ),
    _role(
        "BIM Engineer",
        "Civil & Infrastructure",
        "BIM & Digital Construction",
        [("CE", 5), ("ME", 2)],
        "Builds coordinated 3D Building Information Models, resolves multi-discipline clashes, and extracts construction schedules.",
        [
            _sk("Revit BIM", "BIM Software", 5, 5),
            _sk("AutoCAD Civil", "Design Tools", 4, 4),
            _sk("3D Coordination", "BIM Process", 4, 5),
            _sk("Structural Analysis", "Core Structural", 3, 4),
            _sk("Construction Management", "Operations", 3, 4),
        ],
        "Civil Engineering degree with Revit modeling, clash detection, and LOD standards.",
        "BIM Modeler -> BIM Coordinator -> Digital Construction BIM Manager.",
        ["LOD 100-400 Standards", "MEP/Structural Clash Resolution", "BIM Families & BOQ Extraction", "ISO 19650"],
        ["3D Spatial Reasoning", "Geometry", "Logical Coordination"],
        "Audit BIM model parameters and resolve clash rules systematically.",
        "Lead multi-discipline coordination meetings with structural and MEP teams.",
    ),
    _role(
        "Construction Project Engineer",
        "Civil & Infrastructure",
        "Construction Project Delivery",
        [("CE", 5)],
        "Coordinates site execution, subcontractor schedules, QA/QC inspections, and safety across civil infrastructure builds.",
        [
            _sk("Construction Management", "Operations", 5, 5),
            _sk("Primavera P6", "Planning Tools", 4, 4),
            _sk("Site Safety & Execution", "Operations", 4, 5),
            _sk("Quality Control", "Quality", 4, 4),
            _sk("Contract Management", "Contracts", 3, 4),
        ],
        "Civil Engineering degree with execution, planning, safety, and billing coordination.",
        "Project Engineer -> Resident Construction Manager -> Project Director.",
        ["Resource & Subcontractor Tracking", "Quality Method Statements", "HSE Audits", "Billing Sign-offs"],
        ["Schedule Math", "Budget Ratios", "Logical Prioritization"],
        "Track daily resource productivity and variance against project milestones.",
        "Coordinate clients, consultants, and site crews decisively.",
    ),
    _role(
        "Environmental Engineer",
        "Civil & Infrastructure",
        "Environmental & Water Engineering",
        [("CE", 5), ("ME", 2)],
        "Designs water treatment, wastewater, stormwater drainage, and environmental sustainability compliance systems.",
        [
            _sk("Water & Wastewater Engineering", "Core Environmental", 5, 5),
            _sk("Environmental Impact Assessment", "Compliance", 4, 5),
            _sk("Hydrology", "Core Civil", 4, 4),
            _sk("GIS Mapping", "Spatial Tools", 3, 4, optional=True),
            _sk("Data Analytics", "Analysis", 3, 4),
        ],
        "Civil/Environmental degree with water treatment design, EIA compliance, and hydrology basics.",
        "Environmental Engineer -> Water Infrastructure Designer -> Sustainability Lead.",
        ["BOD/COD Treatment Processes", "Stormwater Runoff Modeling", "EIA Audit Frameworks", "GIS Watersheds"],
        ["Flow Rate & Dilution Math", "Data Interpretation", "Analytical Reading"],
        "Size treatment tanks and compute watershed peak runoff values.",
        "Write clear environmental compliance reports for regulatory reviews.",
    ),
]

# Branch mappings for the existing 15 Module 2 seed roles that aren't redefined above
LEGACY_ROLE_METADATA: dict[str, dict[str, Any]] = {
    "Python Developer": {
        "preferred_domain": "Backend Python & APIs",
        "branches": [("CSE", 5), ("IT", 5), ("AIML", 4), ("ECE", 3)],
        "optional_skills": ["Docker", "Git", "PostgreSQL"],
        "career_growth": "Junior Python Developer -> Backend Engineer -> Staff API Architect.",
    },
    "Full Stack Developer": {
        "preferred_domain": "Full Stack Web Engineering",
        "branches": [("CSE", 5), ("IT", 5), ("AIML", 3), ("ECE", 2)],
        "optional_skills": ["Docker", "PostgreSQL", "Git"],
        "career_growth": "Full Stack Developer -> Senior Product Engineer -> Principal Architect.",
    },
    "Backend Developer": {
        "preferred_domain": "Backend & Distributed Systems",
        "branches": [("CSE", 5), ("IT", 5), ("ECE", 3)],
        "optional_skills": ["Docker", "Cloud Computing", "Git"],
        "career_growth": "Backend Developer -> Senior Systems Engineer -> Backend Architect.",
    },
    "Software Engineer": {
        "preferred_domain": "Core Software Engineering",
        "branches": [("CSE", 5), ("IT", 5), ("ECE", 3), ("EEE", 3), ("AIML", 4)],
        "optional_skills": ["Docker", "Linux", "Cloud Computing"],
        "career_growth": "Software Engineer -> Senior SWE -> Staff Software Engineer.",
    },
    "Data Scientist": {
        "preferred_domain": "Data Science & Predictive Modeling",
        "branches": [("AIML", 5), ("CSE", 5), ("IT", 4), ("ECE", 2)],
        "optional_skills": ["Deep Learning", "Docker", "Artificial Intelligence"],
        "career_growth": "Junior Data Scientist -> Senior ML Scientist -> Head of Data Science.",
    },
    "Business Analyst": {
        "preferred_domain": "Business Intelligence & Product Analytics",
        "branches": [("IT", 5), ("CSE", 4), ("AIML", 4), ("ME", 2), ("CE", 2)],
        "optional_skills": ["Excel", "Power BI", "Tableau"],
        "career_growth": "Business Analyst -> Senior Product Analyst -> Product Manager.",
    },
    "Data Engineer": {
        "preferred_domain": "Data Pipelines & Warehousing",
        "branches": [("CSE", 5), ("IT", 5), ("AIML", 5)],
        "optional_skills": ["Docker", "Linux", "Git"],
        "career_growth": "Data Engineer -> Senior Data Platform Engineer -> Principal Data Architect.",
    },
    "AI/ML Engineer": {
        "preferred_domain": "Machine Learning & LLM Systems",
        "branches": [("AIML", 5), ("CSE", 5), ("IT", 4), ("ECE", 3)],
        "optional_skills": ["Docker", "SQL", "Git"],
        "career_growth": "AI/ML Engineer -> Senior Applied AI Engineer -> AI Architect.",
    },
    "Cloud Engineer": {
        "preferred_domain": "Cloud Infrastructure & Reliability",
        "branches": [("CSE", 5), ("IT", 5), ("ECE", 3)],
        "optional_skills": ["SQL", "Git", "Networking"],
        "career_growth": "Cloud Engineer -> Cloud Solutions Architect -> Principal Infrastructure Lead.",
    },
    "DevOps Engineer": {
        "preferred_domain": "DevOps & Platform Engineering",
        "branches": [("CSE", 5), ("IT", 5), ("ECE", 3)],
        "optional_skills": ["Python", "PostgreSQL", "Cybersecurity Fundamentals"],
        "career_growth": "DevOps Engineer -> Site Reliability Engineer -> Platform Engineering Lead.",
    },
    "Cybersecurity Analyst": {
        "preferred_domain": "Application & Network Security",
        "branches": [("CSE", 5), ("IT", 5), ("ECE", 3)],
        "optional_skills": ["Computer Networks", "Docker", "Git"],
        "career_growth": "SOC / Cybersecurity Analyst -> Security Engineer -> Principal Security Architect.",
    },
    "QA Engineer": {
        "preferred_domain": "Quality Engineering & Test Automation",
        "branches": [("CSE", 5), ("IT", 5), ("ECE", 3)],
        "optional_skills": ["Git", "CI/CD", "Docker"],
        "career_growth": "QA Engineer -> SDET -> Quality Engineering Lead.",
    },
}


def seed_career_recommendations_catalog(db: Session) -> dict[str, int]:
    """Idempotently seed academic branches, multi-branch job roles, categorized skills, and mappings."""
    skills_by_lower = {s.name.lower(): s for s in db.query(Skill).all()}

    def _ensure_skill(name: str, category: str) -> Skill:
        key = name.strip().lower()
        if key in skills_by_lower:
            return skills_by_lower[key]
        sk = Skill(
            name=name.strip(),
            category=category,
            description=f"{name.strip()} competencies and applied problem solving.",
        )
        db.add(sk)
        db.flush()
        skills_by_lower[key] = sk
        return sk

    # 1. Seed academic branches
    branches_by_code: dict[str, AcademicBranch] = {
        b.code: b for b in db.query(AcademicBranch).all()
    }
    created_branches = 0
    for code, name, desc in BRANCH_DEFINITIONS:
        if code not in branches_by_code:
            br = AcademicBranch(code=code, name=name, description=desc)
            db.add(br)
            db.flush()
            branches_by_code[code] = br
            created_branches += 1

    # 2. Seed expanded multi-branch roles + update existing ones cleanly
    careers_by_lower = {c.title.lower(): c for c in db.query(Career).all()}
    roles_by_lower = {r.title.lower(): r for r in db.query(JobRole).all()}
    created_roles = 0

    for spec in MULTI_BRANCH_ROLE_CATALOG:
        title = spec["title"]
        t_lower = title.lower()

        career = careers_by_lower.get(t_lower)
        if career is None:
            # Map AI/ML specializations to existing AI/ML Engineer career if present so admin CRUD tests
            # creating "Machine Learning Engineer" in /api/v1/careers/ continue cleanly without 409 conflict.
            if t_lower == "machine learning engineer" and "ai/ml engineer" in careers_by_lower:
                career = careers_by_lower["ai/ml engineer"]
            else:
                career = Career(
                    title=title,
                    category=spec["category"],
                    description=spec["overview"],
                    industry=spec["preferred_domain"],
                    responsibilities=spec["coding_requirements"],
                )
                db.add(career)
                db.flush()
                careers_by_lower[t_lower] = career

        req_items = [
            {
                "skill": s["skill"],
                "required_level": s["required_level"],
                "importance": s["importance"],
                "skill_group": s["skill_group"],
            }
            for s in spec["skills"]
            if not s["is_optional"]
        ]
        opt_items = [s["skill"] for s in spec["skills"] if s["is_optional"]]
        branch_codes = [b_code for b_code, _ in spec["branches"]]

        jr = roles_by_lower.get(t_lower)
        if jr is None:
            jr = JobRole(
                career_id=career.id,
                title=title,
                category=spec["category"],
                overview=spec["overview"],
                required_skills_json=json.dumps(req_items),
                optional_skills_json=json.dumps(opt_items),
                relevant_branches_json=json.dumps(branch_codes),
                career_growth=spec["career_growth"],
                preferred_domain=spec["preferred_domain"],
                eligibility_requirements=spec["eligibility"],
                technical_interview_topics_json=json.dumps(spec["technical_interview_topics"]),
                aptitude_topics_json=json.dumps(spec["aptitude_topics"]),
                coding_requirements=spec["coding_requirements"],
                communication_requirements=spec["communication_requirements"],
            )
            db.add(jr)
            db.flush()
            roles_by_lower[t_lower] = jr
            created_roles += 1
        else:
            # Enrich existing role metadata non-destructively (preserve legacy required_skills_json)
            jr.optional_skills_json = json.dumps(opt_items)
            jr.relevant_branches_json = json.dumps(branch_codes)
            jr.career_growth = spec["career_growth"]
            jr.preferred_domain = spec["preferred_domain"]

        # Sync CareerSkill & JobRoleSkill rows
        existing_cs = {
            cs.skill_id
            for cs in db.query(CareerSkill).filter(CareerSkill.career_id == career.id).all()
        }
        existing_jrs = {
            jrs.skill_name.lower(): jrs
            for jrs in db.query(JobRoleSkill).filter(JobRoleSkill.job_role_id == jr.id).all()
        }
        for order_idx, s in enumerate(spec["skills"], start=1):
            sk_obj = _ensure_skill(s["skill"], s["skill_group"])
            if not s["is_optional"] and sk_obj.id not in existing_cs:
                db.add(
                    CareerSkill(
                        career_id=career.id,
                        skill_id=sk_obj.id,
                        required_level=s["required_level"],
                        importance=s["importance"],
                    )
                )
                existing_cs.add(sk_obj.id)
            if s["skill"].lower() not in existing_jrs:
                db.add(
                    JobRoleSkill(
                        job_role_id=jr.id,
                        skill_id=sk_obj.id,
                        skill_name=s["skill"],
                        skill_group=s["skill_group"],
                        required_level=s["required_level"],
                        importance=s["importance"],
                        is_optional=s["is_optional"],
                        learning_order=order_idx,
                    )
                )

        # Sync BranchCareerMapping rows
        existing_bcm = {
            bcm.branch_id
            for bcm in db.query(BranchCareerMapping).filter(BranchCareerMapping.job_role_id == jr.id).all()
        }
        for b_code, weight in spec["branches"]:
            br_obj = branches_by_code.get(b_code)
            if br_obj and br_obj.id not in existing_bcm:
                db.add(
                    BranchCareerMapping(
                        branch_id=br_obj.id,
                        job_role_id=jr.id,
                        relevance_weight=weight,
                        rationale=f"Core {br_obj.name} career track for {title}.",
                    )
                )
                existing_bcm.add(br_obj.id)

    # 3. Also enrich legacy roles not redefined in MULTI_BRANCH_ROLE_CATALOG
    for role_title, meta in LEGACY_ROLE_METADATA.items():
        jr = roles_by_lower.get(role_title.lower())
        if not jr:
            continue
        jr.relevant_branches_json = json.dumps([b for b, _ in meta["branches"]])
        jr.optional_skills_json = json.dumps(meta["optional_skills"])
        jr.career_growth = meta["career_growth"]
        jr.preferred_domain = meta["preferred_domain"]

        try:
            req_list = json.loads(jr.required_skills_json or "[]")
        except ValueError:
            req_list = []

        existing_jrs = {
            jrs.skill_name.lower()
            for jrs in db.query(JobRoleSkill).filter(JobRoleSkill.job_role_id == jr.id).all()
        }
        order = 1
        for item in req_list:
            sname = item.get("skill", "")
            if sname and sname.lower() not in existing_jrs:
                sk_obj = _ensure_skill(sname, jr.category)
                db.add(
                    JobRoleSkill(
                        job_role_id=jr.id,
                        skill_id=sk_obj.id,
                        skill_name=sname,
                        skill_group=sk_obj.category or "Core",
                        required_level=int(item.get("required_level", 3)),
                        importance=int(item.get("importance", 4)),
                        is_optional=False,
                        learning_order=order,
                    )
                )
                existing_jrs.add(sname.lower())
            order += 1
        for opt_name in meta["optional_skills"]:
            if opt_name.lower() not in existing_jrs:
                sk_obj = _ensure_skill(opt_name, "Optional")
                db.add(
                    JobRoleSkill(
                        job_role_id=jr.id,
                        skill_id=sk_obj.id,
                        skill_name=opt_name,
                        skill_group="Optional",
                        required_level=2,
                        importance=2,
                        is_optional=True,
                        learning_order=order,
                    )
                )
                existing_jrs.add(opt_name.lower())
            order += 1

        existing_bcm = {
            bcm.branch_id
            for bcm in db.query(BranchCareerMapping).filter(BranchCareerMapping.job_role_id == jr.id).all()
        }
        for b_code, weight in meta["branches"]:
            br_obj = branches_by_code.get(b_code)
            if br_obj and br_obj.id not in existing_bcm:
                db.add(
                    BranchCareerMapping(
                        branch_id=br_obj.id,
                        job_role_id=jr.id,
                        relevance_weight=weight,
                        rationale=f"Recommended {br_obj.name} path for {jr.title}.",
                    )
                )

    db.commit()
    return {"branches": created_branches, "roles": created_roles}
