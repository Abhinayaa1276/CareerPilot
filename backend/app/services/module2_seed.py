"""Idempotent seed data for Module 2 job roles, skills, exams, and verified learning resources."""
from __future__ import annotations

import json
from sqlalchemy.orm import Session

from app.models.career import Career
from app.models.module2 import ExamCatalog, JobRole
from app.models.resource import LearningResource
from app.models.skill import CareerSkill, Skill
from app.services.branch_exam_resource_seed import seed_branch_exams_and_resources
from app.services.career_recommendation_seed import seed_career_recommendations_catalog

SKILL_CATALOG: list[tuple[str, str, str]] = [
    # Programming
    ("Java", "Programming", "Object-oriented programming, collections, concurrency, and JVM ecosystem."),
    ("Python", "Programming", "General-purpose programming, scripting, OOP, and backend/data libraries."),
    ("C", "Programming", "Procedural systems programming, pointers, memory management, and compilation."),
    ("C++", "Programming", "Modern C++, STL containers/algorithms, OOP, and performance-critical coding."),
    ("JavaScript", "Programming", "ES6+, async/await, DOM APIs, and full-stack application scripting."),
    # Web Development
    ("HTML", "Web Development", "Semantic markup, accessibility, forms, and responsive page structure."),
    ("CSS", "Web Development", "Flexbox, Grid, responsive layouts, animations, and Tailwind/utility styling."),
    ("React", "Web Development", "Component architecture, hooks, state management, and SPA routing."),
    ("Node.js", "Web Development", "Event-driven JavaScript runtime, Express/REST services, and npm ecosystem."),
    ("FastAPI", "Web Development", "High-performance Python async REST APIs with Pydantic validation and OpenAPI."),
    # Database
    ("SQL", "Database", "Relational modeling, joins, aggregations, indexing, and query optimization."),
    ("SQLite", "Database", "Embedded relational SQL database engine, transactions, and schema migrations."),
    ("PostgreSQL", "Database", "Enterprise relational database, ACID transactions, CTEs, and query tuning."),
    ("MongoDB", "Database", "Document-oriented NoSQL database, aggregation pipelines, and schema design."),
    # Data and AI
    ("Data Analytics", "Data and AI", "Exploratory data analysis, KPI metrics, dashboards, and business insights."),
    ("Machine Learning", "Data and AI", "Supervised/unsupervised algorithms, feature engineering, and model evaluation."),
    ("Artificial Intelligence", "Data and AI", "LLM workflows, prompt engineering, agentic systems, and applied AI."),
    # Core Software & Supporting Engineering Skills
    ("Data Structures and Algorithms", "Core CS", "Arrays, linked lists, trees, graphs, sorting, hashing, and complexity analysis."),
    ("JDBC", "Backend", "Java Database Connectivity, prepared statements, connection pooling, and transactions."),
    ("Spring Boot", "Backend", "Java enterprise REST microservices, dependency injection, and Spring Data JPA."),
    ("Advanced Java", "Programming", "Multithreading, Streams API, generics, reflection, and JVM tuning."),
    ("REST APIs", "Backend", "HTTP semantics, authentication, status codes, versioning, and OpenAPI specs."),
    ("Git", "Engineering", "Version control, branching strategies, pull requests, and code review workflows."),
    ("Docker", "DevOps & Cloud", "Containerization, Dockerfiles, multi-stage builds, and local compose stacks."),
    ("Cloud Computing", "DevOps & Cloud", "Compute, storage, IAM, networking, serverless, and cloud deployment."),
    ("CI/CD", "DevOps & Cloud", "Automated build, test, and deployment pipelines with GitHub Actions."),
    ("Linux", "Systems", "Shell scripting, file permissions, process inspection, and server administration."),
    ("Cybersecurity Fundamentals", "Security", "OWASP Top 10, cryptography basics, authentication hardening, and network defense."),
    ("Software Testing", "Quality", "Unit testing, integration testing, API verification, and QA automation."),
    ("Statistics", "Data and AI", "Probability distributions, hypothesis testing, regression, and statistical inference."),
]

JOB_ROLE_CATALOG: list[dict] = [
    {
        "title": "Java Developer",
        "category": "Software Development",
        "overview": "Designs, builds, and maintains scalable backend services and enterprise applications using Java, Spring Boot, and relational databases.",
        "required_skills": [
            {"skill": "Java", "required_level": 4, "importance": 5},
            {"skill": "Advanced Java", "required_level": 4, "importance": 4},
            {"skill": "Spring Boot", "required_level": 4, "importance": 5},
            {"skill": "JDBC", "required_level": 3, "importance": 4},
            {"skill": "SQL", "required_level": 4, "importance": 4},
            {"skill": "Data Structures and Algorithms", "required_level": 4, "importance": 5},
            {"skill": "Git", "required_level": 3, "importance": 4},
        ],
        "eligibility_requirements": "Bachelor's degree in CS/IT or equivalent programming portfolio with strong OOP, SQL, and DSA foundations.",
        "technical_interview_topics": ["OOP & SOLID Principles", "Java Collections & Streams", "Multithreading & Concurrency", "JDBC & Spring Boot REST APIs", "SQL Joins & Indexing", "DSA (Arrays, Trees, Graphs)"],
        "aptitude_topics": ["Time & Work", "Percentages & Ratios", "Logical Puzzles", "Data Interpretation"],
        "coding_requirements": "Solve medium-level DSA problems in Java, build CRUD REST services with validation, and debug exception handling.",
        "communication_requirements": "Explain architectural trade-offs clearly, write concise design notes, and walk interviewers through code step-by-step.",
    },
    {
        "title": "Python Developer",
        "category": "Software Development",
        "overview": "Builds backend APIs, automation pipelines, and data-backed web services using Python, FastAPI, SQLAlchemy, and relational databases.",
        "required_skills": [
            {"skill": "Python", "required_level": 4, "importance": 5},
            {"skill": "FastAPI", "required_level": 4, "importance": 5},
            {"skill": "SQL", "required_level": 4, "importance": 4},
            {"skill": "PostgreSQL", "required_level": 3, "importance": 4},
            {"skill": "Data Structures and Algorithms", "required_level": 4, "importance": 4},
            {"skill": "REST APIs", "required_level": 4, "importance": 5},
        ],
        "eligibility_requirements": "CS/IT degree or equivalent demonstrable Python backend projects with automated tests and database modeling.",
        "technical_interview_topics": ["Python Data Model & Decorators", "Asyncio & Concurrency", "FastAPI & Pydantic Validation", "SQLAlchemy ORM & Migrations", "Testing with Pytest"],
        "aptitude_topics": ["Probability", "Permutations & Combinations", "Series & Patterns", "Verbal Reasoning"],
        "coding_requirements": "Implement clean Pythonic functions, handle edge cases, write pytest unit tests, and build validated REST endpoints.",
        "communication_requirements": "Articulate API contracts, error handling decisions, and database normalization choices succinctly.",
    },
    {
        "title": "Full Stack Developer",
        "category": "Software Development",
        "overview": "Delivers end-to-end web products combining modern React interfaces with Node.js or Python backend APIs and persistent SQL/NoSQL storage.",
        "required_skills": [
            {"skill": "JavaScript", "required_level": 4, "importance": 5},
            {"skill": "React", "required_level": 4, "importance": 5},
            {"skill": "HTML", "required_level": 4, "importance": 4},
            {"skill": "CSS", "required_level": 4, "importance": 4},
            {"skill": "Node.js", "required_level": 3, "importance": 4},
            {"skill": "SQL", "required_level": 4, "importance": 4},
            {"skill": "REST APIs", "required_level": 4, "importance": 5},
        ],
        "eligibility_requirements": "Degree or portfolio demonstrating deployed full-stack apps with authentication, responsive UI, and database persistence.",
        "technical_interview_topics": ["React Hooks & State", "Browser Event Loop & Async JS", "Authentication & JWT", "REST API Design", "SQL Schema Design & CORS"],
        "aptitude_topics": ["Quantitative Aptitude", "Logical Deduction", "Reading Comprehension"],
        "coding_requirements": "Build responsive frontend views integrated with authenticated backend APIs and solve medium array/string challenges.",
        "communication_requirements": "Collaborate across UI/backend specs and explain user-flow bottlenecks clearly.",
    },
    {
        "title": "Frontend Developer",
        "category": "Software Development",
        "overview": "Crafts accessible, responsive, high-performance user interfaces using HTML, CSS, JavaScript, and React.",
        "required_skills": [
            {"skill": "HTML", "required_level": 4, "importance": 5},
            {"skill": "CSS", "required_level": 4, "importance": 5},
            {"skill": "JavaScript", "required_level": 4, "importance": 5},
            {"skill": "React", "required_level": 4, "importance": 5},
            {"skill": "Git", "required_level": 3, "importance": 4},
        ],
        "eligibility_requirements": "Strong portfolio of responsive web applications with semantic accessibility and clean state management.",
        "technical_interview_topics": ["Semantic HTML & ARIA", "CSS Grid/Flexbox & Specificity", "JS Closures, Promises & Event Loop", "React Rendering & Hooks", "Web Performance"],
        "aptitude_topics": ["Logical Reasoning", "Visual Pattern Analysis", "Basic Quantitative Math"],
        "coding_requirements": "Build interactive React components from wireframes and implement DOM/array utility algorithms.",
        "communication_requirements": "Translate UX requirements into clear component breakdowns and document accessibility choices.",
    },
    {
        "title": "Backend Developer",
        "category": "Software Development",
        "overview": "Architects reliable server-side logic, authentication, database schemas, and scalable APIs.",
        "required_skills": [
            {"skill": "Python", "required_level": 4, "importance": 5},
            {"skill": "FastAPI", "required_level": 4, "importance": 4},
            {"skill": "SQL", "required_level": 4, "importance": 5},
            {"skill": "PostgreSQL", "required_level": 4, "importance": 4},
            {"skill": "REST APIs", "required_level": 4, "importance": 5},
            {"skill": "Docker", "required_level": 3, "importance": 3},
        ],
        "eligibility_requirements": "Foundations in OS, networking, databases, and backend service implementation.",
        "technical_interview_topics": ["Database Indexing & Transactions", "REST vs Async Workers", "Caching & Rate Limiting", "JWT & Password Security", "Error Handling"],
        "aptitude_topics": ["Speed & Distance", "Profit & Loss", "Logical Puzzles"],
        "coding_requirements": "Write thread-safe/async services, optimize SQL queries, and solve DSA problems.",
        "communication_requirements": "Present API specs, security assumptions, and failure modes clearly.",
    },
    {
        "title": "Software Engineer",
        "category": "Software Development",
        "overview": "Solves complex engineering problems across algorithms, system design, testing, and production software delivery.",
        "required_skills": [
            {"skill": "Data Structures and Algorithms", "required_level": 5, "importance": 5},
            {"skill": "Python", "required_level": 4, "importance": 4},
            {"skill": "Java", "required_level": 4, "importance": 4},
            {"skill": "SQL", "required_level": 4, "importance": 4},
            {"skill": "Git", "required_level": 4, "importance": 4},
            {"skill": "Software Testing", "required_level": 3, "importance": 4},
        ],
        "eligibility_requirements": "CS/Engineering degree or strong coding fundamentals with systems and DSA proficiency.",
        "technical_interview_topics": ["Algorithms & Complexity", "OOP & Design Patterns", "OS & DBMS Fundamentals", "System Design Basics", "Testing & Debugging"],
        "aptitude_topics": ["Probability & Combinatorics", "Logical Reasoning", "Analytical Puzzles"],
        "coding_requirements": "Write optimal time/space solutions for graphs, dynamic programming, trees, and strings.",
        "communication_requirements": "Clarify requirements before coding and justify complexity trade-offs.",
    },
    {
        "title": "Data Analyst",
        "category": "Data and Analytics",
        "overview": "Transforms raw datasets into actionable business insights using SQL, Python, statistics, and clear visualizations.",
        "required_skills": [
            {"skill": "SQL", "required_level": 4, "importance": 5},
            {"skill": "Data Analytics", "required_level": 4, "importance": 5},
            {"skill": "Python", "required_level": 3, "importance": 4},
            {"skill": "Statistics", "required_level": 4, "importance": 5},
        ],
        "eligibility_requirements": "Analytical degree or portfolio of SQL case studies and KPI analysis dashboards.",
        "technical_interview_topics": ["SQL Window Functions & CTEs", "Descriptive & Inferential Statistics", "Data Cleaning", "KPI Metric Design", "A/B Testing Basics"],
        "aptitude_topics": ["Data Interpretation", "Ratios & Percentages", "Averages & Growth Rates"],
        "coding_requirements": "Write complex analytical SQL queries and clean/aggregate datasets in Python.",
        "communication_requirements": "Tell concise data stories tailored to non-technical stakeholders.",
    },
    {
        "title": "Data Scientist",
        "category": "Data and Analytics",
        "overview": "Builds predictive models, statistical experiments, and machine learning pipelines to solve high-impact problems.",
        "required_skills": [
            {"skill": "Python", "required_level": 4, "importance": 5},
            {"skill": "Statistics", "required_level": 4, "importance": 5},
            {"skill": "Machine Learning", "required_level": 4, "importance": 5},
            {"skill": "SQL", "required_level": 4, "importance": 4},
            {"skill": "Data Analytics", "required_level": 4, "importance": 4},
        ],
        "eligibility_requirements": "Strong quantitative background with evaluated end-to-end ML modeling projects.",
        "technical_interview_topics": ["Supervised & Unsupervised ML", "Bias-Variance Tradeoff", "Feature Engineering", "Hypothesis Testing", "Model Evaluation Metrics"],
        "aptitude_topics": ["Probability Distributions", "Linear Algebra & Calculus Basics", "Data Sufficiency"],
        "coding_requirements": "Implement ML evaluation scripts in Python and complex SQL feature aggregations.",
        "communication_requirements": "Explain model assumptions, limitations, and business impact clearly.",
    },
    {
        "title": "Business Analyst",
        "category": "Data and Analytics",
        "overview": "Bridges business stakeholders and engineering teams by analyzing metrics, requirements, and SQL data.",
        "required_skills": [
            {"skill": "Data Analytics", "required_level": 4, "importance": 5},
            {"skill": "SQL", "required_level": 3, "importance": 4},
            {"skill": "Statistics", "required_level": 3, "importance": 4},
        ],
        "eligibility_requirements": "Analytical coursework or case-study portfolio demonstrating requirement gathering and metric analysis.",
        "technical_interview_topics": ["Requirement Elicitation & User Stories", "Funnel & Cohort Metrics", "SQL Querying", "Process Modeling"],
        "aptitude_topics": ["Data Interpretation", "Logical Caselets", "Verbal Critical Reasoning"],
        "coding_requirements": "Write analytical SQL queries and spreadsheet/formula validations.",
        "communication_requirements": "Run structured stakeholder interviews and present crisp executive summaries.",
    },
    {
        "title": "Data Engineer",
        "category": "Data and Analytics",
        "overview": "Builds reliable ETL/ELT pipelines, data warehouses, and scalable storage architectures.",
        "required_skills": [
            {"skill": "Python", "required_level": 4, "importance": 5},
            {"skill": "SQL", "required_level": 5, "importance": 5},
            {"skill": "PostgreSQL", "required_level": 4, "importance": 5},
            {"skill": "MongoDB", "required_level": 3, "importance": 3},
            {"skill": "Cloud Computing", "required_level": 3, "importance": 4},
        ],
        "eligibility_requirements": "Strong SQL/Python skills with hands-on data pipeline and schema optimization experience.",
        "technical_interview_topics": ["Data Modeling (Star/Snowflake)", "SQL Performance Tuning", "Batch vs Streaming ETL", "Data Quality & Idempotency"],
        "aptitude_topics": ["Quantitative Estimation", "Logical Sequencing", "Data Interpretation"],
        "coding_requirements": "Build Python ingestion scripts and optimize multi-join SQL transformations.",
        "communication_requirements": "Document data contracts, lineage, and SLA guarantees clearly.",
    },
    {
        "title": "AI/ML Engineer",
        "category": "Other Technology Roles",
        "overview": "Productionizes machine learning and LLM agent systems with FastAPI services, evaluation, and observability.",
        "required_skills": [
            {"skill": "Python", "required_level": 5, "importance": 5},
            {"skill": "Machine Learning", "required_level": 4, "importance": 5},
            {"skill": "Artificial Intelligence", "required_level": 4, "importance": 5},
            {"skill": "FastAPI", "required_level": 4, "importance": 4},
            {"skill": "Docker", "required_level": 3, "importance": 4},
        ],
        "eligibility_requirements": "Strong Python engineering and ML/LLM application deployment portfolio.",
        "technical_interview_topics": ["LLM Orchestration & RAG", "Embeddings & Vector Search", "Model Serving with FastAPI", "Evaluation & Guardrails", "MLOps"],
        "aptitude_topics": ["Probability & Linear Algebra", "Logical Deduction", "Analytical Reasoning"],
        "coding_requirements": "Implement ML/LLM inference APIs, structured output validation, and async Python pipelines.",
        "communication_requirements": "Explain latency, cost, accuracy, and hallucination mitigation strategies.",
    },
    {
        "title": "Cloud Engineer",
        "category": "Other Technology Roles",
        "overview": "Provisions, secures, and optimizes cloud infrastructure, networking, and scalable managed services.",
        "required_skills": [
            {"skill": "Cloud Computing", "required_level": 4, "importance": 5},
            {"skill": "Linux", "required_level": 4, "importance": 5},
            {"skill": "Docker", "required_level": 4, "importance": 4},
            {"skill": "Python", "required_level": 3, "importance": 4},
            {"skill": "CI/CD", "required_level": 3, "importance": 4},
        ],
        "eligibility_requirements": "Foundational knowledge of Linux, networking, IAM, and cloud architecture.",
        "technical_interview_topics": ["VPC, Subnets & DNS", "IAM Least Privilege", "Containers & Autoscaling", "Backup & Disaster Recovery"],
        "aptitude_topics": ["Network Latency Estimation", "Logical Troubleshooting", "Quantitative Math"],
        "coding_requirements": "Write shell/Python automation scripts and declarative infrastructure configs.",
        "communication_requirements": "Write clear incident postmortems and architecture review docs.",
    },
    {
        "title": "DevOps Engineer",
        "category": "Other Technology Roles",
        "overview": "Automates CI/CD pipelines, containerization, observability, and reliable production deployments.",
        "required_skills": [
            {"skill": "Docker", "required_level": 4, "importance": 5},
            {"skill": "CI/CD", "required_level": 4, "importance": 5},
            {"skill": "Linux", "required_level": 4, "importance": 5},
            {"skill": "Git", "required_level": 4, "importance": 5},
            {"skill": "Cloud Computing", "required_level": 4, "importance": 4},
        ],
        "eligibility_requirements": "Hands-on experience automating build/test/deploy workflows and containerized apps.",
        "technical_interview_topics": ["Docker Multi-Stage Builds", "CI/CD Pipeline Stages", "Linux Process & Network Debugging", "Monitoring & Logging"],
        "aptitude_topics": ["Logical Diagnostics", "Throughput/Capacity Math", "Verbal Reasoning"],
        "coding_requirements": "Author automated test/release workflows and bash/Python operational scripts.",
        "communication_requirements": "Coordinate smoothly across dev, QA, and security teams during releases.",
    },
    {
        "title": "Cybersecurity Analyst",
        "category": "Other Technology Roles",
        "overview": "Protects applications, networks, and user identities through threat detection, vulnerability assessment, and secure controls.",
        "required_skills": [
            {"skill": "Cybersecurity Fundamentals", "required_level": 4, "importance": 5},
            {"skill": "Linux", "required_level": 4, "importance": 4},
            {"skill": "Python", "required_level": 3, "importance": 4},
            {"skill": "SQL", "required_level": 3, "importance": 3},
        ],
        "eligibility_requirements": "Understanding of TCP/IP, OWASP Top 10, authentication security, and log analysis.",
        "technical_interview_topics": ["OWASP Top 10 & SQLi/XSS Mitigation", "TLS/Hashing/JWT Security", "SIEM & Incident Triage", "Network Ports & Protocols"],
        "aptitude_topics": ["Pattern Recognition", "Logical Deduction", "Analytical Reading"],
        "coding_requirements": "Write Python log-parsing/security audit scripts and identify vulnerable code patterns.",
        "communication_requirements": "Produce clear risk assessments and remediation steps for developers.",
    },
    {
        "title": "QA Engineer",
        "category": "Other Technology Roles",
        "overview": "Ensures software quality through structured test plans, API verification, automated regression suites, and bug triage.",
        "required_skills": [
            {"skill": "Software Testing", "required_level": 4, "importance": 5},
            {"skill": "Python", "required_level": 3, "importance": 4},
            {"skill": "JavaScript", "required_level": 3, "importance": 4},
            {"skill": "SQL", "required_level": 3, "importance": 4},
            {"skill": "REST APIs", "required_level": 3, "importance": 4},
        ],
        "eligibility_requirements": "Strong attention to detail with automated UI/API testing experience.",
        "technical_interview_topics": ["Test Pyramid & Edge-Case Design", "API Status & Schema Validation", "Bug Lifecycle & Root Cause", "SQL Verification"],
        "aptitude_topics": ["Boundary Logic", "Logical Puzzles", "Verbal Precision"],
        "coding_requirements": "Write automated pytest/Playwright test scripts and SQL data verification queries.",
        "communication_requirements": "Write reproducible bug reports and crisp release-readiness summaries.",
    },
]

EXAM_CATALOG: list[dict] = [
    {
        "name": "Campus Placement Preparation",
        "category": "Placement Preparation",
        "description": "Structured preparation across aptitude, reasoning, verbal, programming fundamentals, coding assessments, technical MCQs, and communication.",
        "sections": [
            "Quantitative Aptitude",
            "Logical Reasoning",
            "Verbal Ability",
            "Programming Fundamentals",
            "Coding Assessments",
            "Technical MCQs",
            "Communication Assessments",
        ],
        "syllabus": {
            "Quantitative Aptitude": ["Percentages & Profit/Loss", "Time, Speed & Distance", "Time & Work", "Permutations, Combinations & Probability", "Data Interpretation"],
            "Logical Reasoning": ["Arrangements & Puzzles", "Syllogisms", "Coding-Decoding & Series", "Data Sufficiency"],
            "Verbal Ability": ["Reading Comprehension", "Grammar & Sentence Correction", "Vocabulary & Para-jumbles"],
            "Programming Fundamentals": ["Variables, Loops & Functions", "OOP Concepts", "Memory & Recursion", "Time & Space Complexity"],
            "Coding Assessments": ["Arrays & Strings", "Hashing & Two Pointers", "Stacks, Queues & Linked Lists", "Trees & Basic Graphs"],
            "Technical MCQs": ["DBMS & SQL", "Operating Systems", "Computer Networks", "OOP & Language Basics"],
            "Communication Assessments": ["Self-Introduction & STAR Method", "Project Explanation", "Listening & Structured Clarity"],
        },
        "official_notice": "Company-specific round structures vary by employer; always verify the current hiring notification for exact test durations and cutoffs.",
    },
    {
        "name": "GATE (Computer Science & IT)",
        "category": "Competitive Exams",
        "description": "Core Computer Science & Engineering fundamentals plus Engineering Mathematics and General Aptitude.",
        "sections": [
            "General Aptitude",
            "Engineering Mathematics",
            "Algorithms & Data Structures",
            "Operating Systems & DBMS",
            "Computer Networks & COA",
            "Theory of Computation & Compiler Design",
        ],
        "syllabus": {
            "General Aptitude": ["Verbal Aptitude", "Quantitative Aptitude", "Analytical & Spatial Aptitude"],
            "Engineering Mathematics": ["Discrete Mathematics", "Linear Algebra", "Calculus", "Probability & Statistics"],
            "Algorithms & Data Structures": ["Asymptotic Analysis", "Sorting & Searching", "Trees & Graphs", "Greedy & Dynamic Programming"],
            "Operating Systems & DBMS": ["Process Scheduling & Synchronization", "Memory Management", "ER Model, Normalization & SQL", "Transactions & Indexing"],
            "Computer Networks & COA": ["TCP/IP, Routing & Congestion Control", "Pipelining & Cache Memory", "Digital Logic"],
            "Theory of Computation & Compiler Design": ["Finite Automata & CFG", "Undecidability", "Lexical Analysis & Parsing"],
        },
        "official_notice": "Always verify exact annual exam dates, paper codes, marking rules, and eligibility criteria on the official GATE organizing institute portal.",
    },
    {
        "name": "GRE General Test",
        "category": "Competitive Exams",
        "description": "Graduate admissions assessment focused on Verbal Reasoning, Quantitative Reasoning, and Analytical Writing.",
        "sections": ["Verbal Reasoning", "Quantitative Reasoning", "Analytical Writing"],
        "syllabus": {
            "Verbal Reasoning": ["Reading Comprehension", "Text Completion", "Sentence Equivalence"],
            "Quantitative Reasoning": ["Arithmetic", "Algebra", "Geometry", "Data Analysis & Probability"],
            "Analytical Writing": ["Analyze an Issue Essay Structure", "Evidence & Counterargument Clarity"],
        },
        "official_notice": "Always verify current official ETS GRE test duration, section structure, and score reporting rules on ets.org before scheduling.",
    },
    {
        "name": "CAT",
        "category": "Competitive Exams",
        "description": "Management entrance preparation spanning Verbal Ability & Reading Comprehension, Data Interpretation & Logical Reasoning, and Quantitative Ability.",
        "sections": ["VARC", "DILR", "Quantitative Ability"],
        "syllabus": {
            "VARC": ["Reading Comprehension Passages", "Para Summary", "Para Jumbles & Odd One Out"],
            "DILR": ["Tables & Charts", "Games & Tournaments", "Venn Diagrams", "Scheduling & Routing Puzzles"],
            "Quantitative Ability": ["Arithmetic", "Algebra", "Number Systems", "Geometry & Mensuration", "Modern Math"],
        },
        "official_notice": "Always verify current annual official IIM CAT registration dates, slot timings, and eligibility requirements on the official CAT portal.",
    },
]

VERIFIED_RESOURCES: list[dict] = [
    {"skill": "Java", "title": "Dev.java Official Java Tutorials", "url": "https://dev.java/learn/", "type": "documentation", "difficulty": "beginner", "provider": "Oracle"},
    {"skill": "Spring Boot", "title": "Spring Boot Official Guides", "url": "https://spring.io/guides", "type": "documentation", "difficulty": "intermediate", "provider": "VMware Spring"},
    {"skill": "Python", "title": "Official Python 3 Tutorial", "url": "https://docs.python.org/3/tutorial/", "type": "documentation", "difficulty": "beginner", "provider": "Python Software Foundation"},
    {"skill": "FastAPI", "title": "FastAPI Official User Guide", "url": "https://fastapi.tiangolo.com/tutorial/", "type": "documentation", "difficulty": "intermediate", "provider": "Tiangolo"},
    {"skill": "JavaScript", "title": "MDN JavaScript Guide", "url": "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide", "type": "documentation", "difficulty": "beginner", "provider": "MDN"},
    {"skill": "React", "title": "React Official Learn Documentation", "url": "https://react.dev/learn", "type": "documentation", "difficulty": "beginner", "provider": "Meta Open Source"},
    {"skill": "HTML", "title": "MDN HTML Elements & Semantics", "url": "https://developer.mozilla.org/en-US/docs/Web/HTML", "type": "documentation", "difficulty": "beginner", "provider": "MDN"},
    {"skill": "CSS", "title": "MDN CSS Layout & Flexbox/Grid", "url": "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/CSS_layout", "type": "documentation", "difficulty": "beginner", "provider": "MDN"},
    {"skill": "Node.js", "title": "Node.js Official Learn Guides", "url": "https://nodejs.org/en/learn/getting-started/introduction-to-nodejs", "type": "documentation", "difficulty": "beginner", "provider": "OpenJS Foundation"},
    {"skill": "SQL", "title": "PostgreSQL SQL Tutorial", "url": "https://www.postgresql.org/docs/current/tutorial-sql.html", "type": "documentation", "difficulty": "beginner", "provider": "PostgreSQL"},
    {"skill": "SQLite", "title": "SQLite Official Documentation", "url": "https://www.sqlite.org/docs.html", "type": "documentation", "difficulty": "beginner", "provider": "SQLite"},
    {"skill": "PostgreSQL", "title": "PostgreSQL Official Manuals", "url": "https://www.postgresql.org/docs/current/", "type": "documentation", "difficulty": "intermediate", "provider": "PostgreSQL"},
    {"skill": "MongoDB", "title": "MongoDB University & Docs", "url": "https://www.mongodb.com/docs/manual/tutorial/", "type": "documentation", "difficulty": "beginner", "provider": "MongoDB"},
    {"skill": "Machine Learning", "title": "scikit-learn User Guide", "url": "https://scikit-learn.org/stable/user_guide.html", "type": "documentation", "difficulty": "intermediate", "provider": "scikit-learn"},
    {"skill": "Artificial Intelligence", "title": "LangGraph Official Concepts", "url": "https://langchain-ai.github.io/langgraph/", "type": "documentation", "difficulty": "intermediate", "provider": "LangChain"},
    {"skill": "C", "title": "cppreference C Documentation", "url": "https://en.cppreference.com/w/c", "type": "documentation", "difficulty": "beginner", "provider": "cppreference"},
    {"skill": "C++", "title": "cppreference C++ Documentation", "url": "https://en.cppreference.com/w/cpp", "type": "documentation", "difficulty": "intermediate", "provider": "cppreference"},
]


def seed_module2_catalog(db: Session) -> dict[str, int]:
    """Idempotently ensure Module 2 skills, careers, job roles, exams, and verified resources exist."""
    skill_map: dict[str, Skill] = {
        s.name.lower(): s for s in db.query(Skill).all()
    }
    created_skills = 0
    for name, category, desc in SKILL_CATALOG:
        key = name.lower()
        if key not in skill_map:
            obj = Skill(name=name, category=category, description=desc)
            db.add(obj)
            db.flush()
            skill_map[key] = obj
            created_skills += 1

    career_map: dict[str, Career] = {
        c.title.lower(): c for c in db.query(Career).all()
    }
    job_map: dict[str, JobRole] = {
        j.title.lower(): j for j in db.query(JobRole).all()
    }
    created_jobs = 0

    for item in JOB_ROLE_CATALOG:
        title_key = item["title"].lower()
        career = career_map.get(title_key)
        if career is None:
            career = Career(
                title=item["title"],
                category=item["category"],
                description=item["overview"],
                industry="Technology",
                responsibilities=item["coding_requirements"],
            )
            db.add(career)
            db.flush()
            career_map[title_key] = career

        # Ensure CareerSkill mappings exist
        existing_cs = {
            cs.skill_id
            for cs in db.query(CareerSkill).filter(CareerSkill.career_id == career.id).all()
        }
        for req in item["required_skills"]:
            sk = skill_map.get(req["skill"].lower())
            if sk and sk.id not in existing_cs:
                db.add(
                    CareerSkill(
                        career_id=career.id,
                        skill_id=sk.id,
                        required_level=req["required_level"],
                        importance=req["importance"],
                    )
                )

        if title_key not in job_map:
            jr = JobRole(
                career_id=career.id,
                title=item["title"],
                category=item["category"],
                overview=item["overview"],
                required_skills_json=json.dumps(item["required_skills"]),
                eligibility_requirements=item["eligibility_requirements"],
                technical_interview_topics_json=json.dumps(item["technical_interview_topics"]),
                aptitude_topics_json=json.dumps(item["aptitude_topics"]),
                coding_requirements=item["coding_requirements"],
                communication_requirements=item["communication_requirements"],
            )
            db.add(jr)
            db.flush()
            job_map[title_key] = jr
            created_jobs += 1

    existing_exams = {e.name.lower() for e in db.query(ExamCatalog).all()}
    created_exams = 0
    for exam in EXAM_CATALOG:
        if exam["name"].lower() not in existing_exams:
            db.add(
                ExamCatalog(
                    name=exam["name"],
                    category=exam["category"],
                    description=exam["description"],
                    syllabus_json=json.dumps(exam["syllabus"]),
                    sections_json=json.dumps(exam["sections"]),
                    official_notice=exam["official_notice"],
                )
            )
            created_exams += 1

    existing_urls = {r.url for r in db.query(LearningResource).all()}
    created_resources = 0
    for res in VERIFIED_RESOURCES:
        if res["url"] not in existing_urls:
            sk = skill_map.get(res["skill"].lower())
            db.add(
                LearningResource(
                    skill_id=sk.id if sk else None,
                    title=res["title"],
                    url=res["url"],
                    resource_type=res["type"],
                    difficulty=res["difficulty"],
                    provider=res["provider"],
                    is_verified=True,
                    description=f"Official documentation and learning guide for {res['skill']}.",
                )
            )
            created_resources += 1

    db.commit()
    rec_counts = seed_career_recommendations_catalog(db)
    branch_exam_counts = seed_branch_exams_and_resources(db)
    return {
        "created_skills": created_skills + branch_exam_counts.get("added_skills", 0),
        "created_jobs": created_jobs + rec_counts.get("roles", 0),
        "created_exams": created_exams + branch_exam_counts.get("created_exams", 0),
        "created_resources": created_resources + branch_exam_counts.get("added_resources", 0),
        "created_branches": rec_counts.get("branches", 0),
    }
