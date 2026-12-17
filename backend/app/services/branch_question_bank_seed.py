"""Curated branch-wise and common question banks for Practical Assessments and Daily Quizzes."""
from __future__ import annotations

import json
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.assessment import Assessment, AssessmentQuestion
from app.models.module2 import Quiz, QuizQuestion
from app.models.user import User

_BANK_SEEDED_ENGINE_IDS: set[int] = set()


def _num_q(
    branch: str,
    subject: str,
    topic: str,
    difficulty: str,
    question: str,
    expected_numeric: float,
    tolerance: float,
    unit: str,
    explanation: str,
    *,
    roles: list[str] | None = None,
    marks: float = 5.0,
) -> dict[str, Any]:
    return {
        "branch_code": branch,
        "subject": subject,
        "topic": topic,
        "difficulty": difficulty,
        "answer_format": "numerical",
        "question_type": "numerical",
        "programming_required": False,
        "question": question,
        "expected_numeric": expected_numeric,
        "tolerance": tolerance,
        "unit": unit,
        "correct_answer": str(expected_numeric),
        "explanation": explanation,
        "related_roles": roles or [],
        "marks": marks,
    }


def _wrt_q(
    branch: str,
    subject: str,
    topic: str,
    difficulty: str,
    question: str,
    key_concepts: list[str],
    explanation: str,
    *,
    roles: list[str] | None = None,
    programming_required: bool = False,
    min_length: int = 60,
    max_length: int = 1200,
    marks: float = 5.0,
) -> dict[str, Any]:
    return {
        "branch_code": branch,
        "subject": subject,
        "topic": topic,
        "difficulty": difficulty,
        "answer_format": "written",
        "question_type": "written",
        "programming_required": programming_required,
        "question": question,
        "rubric": {
            "key_concepts": key_concepts,
            "min_words": 15,
            "max_words": 250,
            "evaluation_criteria": "Technical accuracy, cause/mechanism identification, and practical solution steps.",
        },
        "min_length": min_length,
        "max_length": max_length,
        "correct_answer": "; ".join(key_concepts),
        "explanation": explanation,
        "related_roles": roles or [],
        "marks": marks,
    }


def _mcq(
    category: str,
    branch: str,
    subject: str,
    topic: str,
    difficulty: str,
    question_text: str,
    options: list[str],
    correct_answer: str,
    explanation: str,
    *,
    roles: list[str] | None = None,
    programming_required: bool = False,
) -> dict[str, Any]:
    return {
        "category": category,
        "branch_code": branch,
        "subject": subject,
        "topic": topic,
        "difficulty": difficulty,
        "question_format": "mcq",
        "question_text": question_text,
        "options": options,
        "correct_answer": correct_answer,
        "explanation": explanation,
        "related_roles": roles or [],
        "programming_required": programming_required,
    }


PRACTICAL_QUESTION_BANK: list[dict[str, Any]] = [
    # ---------------- CIVIL ENGINEERING (CE) ----------------
    _num_q(
        "CE",
        "Quantity Surveying",
        "Concrete Volume Estimation",
        "beginner",
        "A rectangular reinforced concrete footing measures 2.5 m long, 2.0 m wide, and 0.4 m deep. Calculate the wet volume of concrete required (in cubic meters).",
        2.0,
        0.02,
        "m^3",
        "Wet volume = Length x Width x Depth = 2.5 x 2.0 x 0.4 = 2.00 m^3.",
        roles=["Site Engineer", "Quantity Surveyor", "Civil Site Engineer", "Structural Design Engineer"],
    ),
    _num_q(
        "CE",
        "Concrete Technology",
        "Cement Bag Estimation",
        "intermediate",
        "For 1 m^3 of dry mortar/concrete requiring 1.54 m^3 dry volume in a 1:2:4 nominal mix (sum of proportions = 7), assuming 1 m^3 cement weighs 1440 kg and 1 bag = 50 kg, how many cement bags are required? (Round to 2 decimals)",
        6.34,
        0.15,
        "bags",
        "Cement volume = (1 / 7) x 1.54 = 0.22 m^3. Weight = 0.22 x 1440 = 316.8 kg. Bags = 316.8 / 50 = 6.336 ~ 6.34 bags.",
        roles=["Site Engineer", "Quantity Surveyor", "Civil Site Engineer"],
    ),
    _num_q(
        "CE",
        "Structural Analysis",
        "Bending Moment",
        "intermediate",
        "A simply supported beam of span 6 m carries a uniformly distributed load (UDL) of 10 kN/m over its entire span. Calculate the maximum bending moment at mid-span (in kN-m).",
        45.0,
        0.2,
        "kN-m",
        "Maximum bending moment M_max = (w * L^2) / 8 = (10 * 6^2) / 8 = 360 / 8 = 45 kN-m.",
        roles=["Structural Design Engineer", "Site Engineer", "Planning Engineer"],
    ),
    _num_q(
        "CE",
        "Surveying",
        "Leveling & Reduced Level",
        "beginner",
        "In leveling, the Benchmark Reduced Level (RL) is 100.00 m. The backsight (BS) on the benchmark is 1.45 m and the foresight (FS) on station A is 2.15 m. Calculate the Reduced Level of station A (in m).",
        99.3,
        0.02,
        "m",
        "Height of Instrument HI = 100.00 + 1.45 = 101.45 m. RL of A = HI - FS = 101.45 - 2.15 = 99.30 m.",
        roles=["Site Engineer", "Civil Site Engineer"],
    ),
    _num_q(
        "CE",
        "Geotechnical Engineering",
        "Void Ratio",
        "intermediate",
        "A soil sample has a porosity (n) of 0.40 (40%). Calculate its void ratio (e). (Give decimal answer)",
        0.67,
        0.03,
        "ratio",
        "Void ratio e = n / (1 - n) = 0.40 / (1 - 0.40) = 0.40 / 0.60 = 0.667.",
        roles=["Site Engineer", "Geotechnical Engineer", "Structural Design Engineer"],
    ),
    _wrt_q(
        "CE",
        "Concrete Technology",
        "Concrete Defects & Curing",
        "intermediate",
        "Explain the primary causes of honeycombing in freshly stripped reinforced concrete columns on a construction site and outline concrete preventive and remedial measures.",
        ["vibration", "compaction", "water-cement", "workability", "cover", "segregation", "grouting"],
        "Honeycombing results from inadequate needle vibration, congested reinforcement blocking aggregate flow, high drop height causing segregation, or leaky formwork. Prevention requires proper slump, layered pouring with calibrated vibrators, and adequate clear bar spacing; repair requires chipping loose pockets and non-shrink epoxy/cementitious grouting.",
        roles=["Site Engineer", "Civil Site Engineer", "Quality Engineer"],
    ),
    _wrt_q(
        "CE",
        "Geotechnical Engineering",
        "Retaining Wall Drainage",
        "advanced",
        "A cantilever retaining wall retaining saturated clay backfill shows outward tilting after heavy monsoon rains. Analyze the engineering cause and propose a practical drainage & structural stabilization strategy.",
        ["hydrostatic", "pore water pressure", "weep holes", "filter", "backfill", "shear"],
        "Saturation increases hydrostatic and pore water pressure behind the stem while reducing soil shear strength. Remediation includes installing weep holes with geotextile/granular filter media, perforated sub-drains behind the stem, relieving surcharge, and adding tie-backs or counterfort bracing if factor of safety against overturning/sliding is insufficient.",
        roles=["Structural Design Engineer", "Site Engineer", "Civil Site Engineer"],
    ),
    # ---------------- ELECTRICAL & ELECTRONICS ENGINEERING (EEE) ----------------
    _num_q(
        "EEE",
        "Electrical Machines",
        "Transformer Efficiency",
        "intermediate",
        "A 100 kVA single-phase transformer has core (iron) loss of 1.2 kW and full-load copper loss of 1.8 kW. Calculate the percentage efficiency at full load and 0.8 lagging power factor. (Round to 2 decimals)",
        96.39,
        0.2,
        "%",
        "Output power P_out = 100 * 0.8 = 80 kW. Total loss = 1.2 + 1.8 = 3.0 kW. Efficiency = (80 / (80 + 3.0)) * 100 = 8000 / 83 = 96.39%.",
        roles=["Electrical Design Engineer", "Power Systems Engineer"],
    ),
    _num_q(
        "EEE",
        "Electrical Circuits",
        "Parallel Circuit Current",
        "beginner",
        "Two resistors of 10 ohm and 40 ohm are connected in parallel across a 24 V DC supply. Calculate the total supply current drawn (in Amperes).",
        3.0,
        0.05,
        "A",
        "R_eq = (10 * 40) / (10 + 40) = 400 / 50 = 8 ohm. Total current I = V / R_eq = 24 / 8 = 3.0 A.",
        roles=["Electrical Design Engineer", "Control Systems Engineer"],
    ),
    _num_q(
        "EEE",
        "Power Systems",
        "Power Factor Correction",
        "advanced",
        "An industrial plant draws 400 kW at 0.8 lagging power factor (tan phi1 = 0.75). What reactive power (in kVAR) must capacitor banks supply to raise the power factor to 1.0 (unity)?",
        300.0,
        1.0,
        "kVAR",
        "Initial reactive power Q1 = P * tan(acos(0.8)) = 400 * 0.75 = 300 kVAR. Target Q2 = 0 kVAR at unity PF, so capacitor kVAR = 300 kVAR.",
        roles=["Power Systems Engineer", "Electrical Design Engineer", "Renewable Energy Engineer"],
    ),
    _num_q(
        "EEE",
        "Control Systems",
        "Damping Ratio",
        "intermediate",
        "A second-order unity-feedback system has characteristic equation s^2 + 6s + 25 = 0. Calculate its damping ratio (zeta).",
        0.6,
        0.02,
        "ratio",
        "Natural frequency omega_n = sqrt(25) = 5 rad/s. Since 2*zeta*omega_n = 6, zeta = 6 / (2 * 5) = 0.60.",
        roles=["Control Systems Engineer", "Automation Engineer"],
    ),
    _wrt_q(
        "EEE",
        "Power Systems",
        "Transformer Protection & Overheating",
        "intermediate",
        "A distribution transformer triggers a Buchholz alarm followed by a winding temperature trip under peak summer load. Explain the physical mechanism behind the Buchholz relay actuation and your step-by-step diagnostic checklist before re-energizing.",
        ["gas", "insulation", "oil", "dissolved", "overload", "megger", "buchholz"],
        "Incipient thermal/electrical faults decompose transformer oil and cellulose insulation, generating gas bubbles that accumulate in the Buchholz chamber and tilt the alarm float. Before re-energizing, isolate the unit, test gas sample & Dissolved Gas Analysis (DGA), perform insulation resistance (Megger) and winding ratio/resistance tests, inspect cooling fans/oil level, and verify load balancing.",
        roles=["Power Systems Engineer", "Electrical Design Engineer"],
    ),
    # ---------------- ELECTRONICS & COMMUNICATION ENGINEERING (ECE) ----------------
    _num_q(
        "ECE",
        "Signal Processing",
        "Nyquist Sampling Rate",
        "beginner",
        "An analog sensor signal has a maximum frequency component of 4.5 kHz. What is the minimum theoretical Nyquist sampling rate required to reconstruct the signal without aliasing (in kHz)?",
        9.0,
        0.05,
        "kHz",
        "By Nyquist-Shannon sampling theorem, f_s >= 2 * f_max = 2 * 4.5 kHz = 9.0 kHz.",
        roles=["Signal Processing Engineer", "Embedded Systems Engineer", "Telecom Engineer"],
    ),
    _num_q(
        "ECE",
        "Communication Systems",
        "Shannon Channel Capacity",
        "intermediate",
        "A communication channel has bandwidth B = 3 kHz and Signal-to-Noise Ratio SNR = 31 (linear power ratio). Calculate the maximum theoretical channel capacity in kbps.",
        15.0,
        0.1,
        "kbps",
        "Shannon capacity C = B * log2(1 + SNR) = 3 * log2(1 + 31) = 3 * log2(32) = 3 * 5 = 15 kbps.",
        roles=["Telecom Engineer", "Communication Engineer"],
    ),
    _num_q(
        "ECE",
        "Digital Electronics",
        "Timer Frequency Calculation",
        "intermediate",
        "An astable 555 timer uses R1 = 1 kOhm, R2 = 2 kOhm, and C = 10 microFarad. Using f = 1.44 / ((R1 + 2*R2)*C), compute the oscillation frequency in Hz.",
        28.8,
        0.3,
        "Hz",
        "R1 + 2*R2 = 1000 + 4000 = 5000 ohm. Time denominator = 5000 * 10e-6 = 0.05 s. f = 1.44 / 0.05 = 28.8 Hz.",
        roles=["Hardware Design Engineer", "Embedded Systems Engineer", "VLSI Design Engineer"],
    ),
    _wrt_q(
        "ECE",
        "Embedded Systems",
        "Interrupt Latency & Debouncing",
        "intermediate",
        "In a microcontroller-based industrial controller, an external push-button interrupt triggers multiple false counts and delays a critical UART packet. Explain why this happens and propose a robust hardware/firmware solution.",
        ["bounce", "debounce", "isr", "interrupt", "latency", "flag", "ring buffer"],
        "Mechanical switches exhibit contact bounce generating multiple rapid edge interrupts; long blocking work inside an ISR starves UART interrupts. Solve using RC/Schmitt hardware filtering or timer-based software debouncing, keeping ISRs short (set volatile flags / push to ring buffer), and configuring NVIC interrupt priorities.",
        roles=["Embedded Systems Engineer", "Firmware Engineer", "IoT Developer"],
        programming_required=True,
    ),
    _wrt_q(
        "ECE",
        "Signal Processing",
        "ADC Aliasing Mitigation",
        "intermediate",
        "Explain how aliasing occurs when digitizing noisy analog signals in an Analog-to-Digital Converter (ADC) front-end and specify the role and cutoff selection of an anti-aliasing filter.",
        ["nyquist", "folding", "low-pass", "cutoff", "sampling", "oversampling"],
        "Frequencies above f_s/2 fold back into the baseband and become indistinguishable from real signal tones. A pre-sampling analog low-pass anti-aliasing filter attenuates components above f_s/2 prior to ADC capture; practical designs choose cutoff slightly below f_s/2 or oversample to relax analog filter roll-off.",
        roles=["Hardware Design Engineer", "Signal Processing Engineer", "Telecom Engineer"],
    ),
    # ---------------- MECHANICAL ENGINEERING (ME) ----------------
    _num_q(
        "ME",
        "Thermodynamics",
        "Carnot Efficiency",
        "beginner",
        "A reversible Carnot heat engine operates between a hot reservoir at 600 K and a cold reservoir at 300 K. Calculate its thermal efficiency in percent (%).",
        50.0,
        0.2,
        "%",
        "Carnot efficiency eta = (1 - T_c / T_h) * 100 = (1 - 300/600) * 100 = 50.0%.",
        roles=["Mechanical Design Engineer", "Automotive Engineer", "Production Engineer"],
    ),
    _num_q(
        "ME",
        "Strength of Materials",
        "Axial Tensile Stress",
        "beginner",
        "A circular steel rod of cross-sectional area 500 mm^2 carries an axial tensile load of 40 kN (40,000 N). Calculate the axial stress in MPa (N/mm^2).",
        80.0,
        0.2,
        "MPa",
        "Stress sigma = Force / Area = 40,000 N / 500 mm^2 = 80 N/mm^2 = 80 MPa.",
        roles=["Mechanical Design Engineer", "Quality Engineer", "CAD Engineer"],
    ),
    _num_q(
        "ME",
        "Fluid Mechanics",
        "Continuity Equation",
        "intermediate",
        "Water flows steadily through a pipe whose diameter narrows from 20 cm (where velocity is 2 m/s) to 10 cm. Calculate the water velocity at the 10 cm section (in m/s).",
        8.0,
        0.05,
        "m/s",
        "By continuity A1*V1 = A2*V2 -> (D1/D2)^2 * V1 = (20/10)^2 * 2 = 4 * 2 = 8.0 m/s.",
        roles=["Mechanical Design Engineer", "Manufacturing Engineer"],
    ),
    _num_q(
        "ME",
        "Heat Transfer",
        "Steady-State Conduction",
        "intermediate",
        "A flat wall of area 2 m^2 and thickness 0.1 m has thermal conductivity k = 50 W/(m*K). If the temperature difference across the wall is 20 K, calculate the steady-state heat transfer rate in Watts (W).",
        20000.0,
        50.0,
        "W",
        "Fourier's law: Q = (k * A * dT) / L = (50 * 2 * 20) / 0.1 = 20,000 W (20 kW).",
        roles=["Mechanical Design Engineer", "Automotive Engineer"],
    ),
    _wrt_q(
        "ME",
        "Fluid Mechanics",
        "Centrifugal Pump Cavitation",
        "intermediate",
        "A centrifugal water pump experiences loud rattling noise, severe vibration, and impeller pitting near the eye. Identify the phenomenon, explain its physical cause using NPSH, and state three practical design/operational remedies.",
        ["cavitation", "vapor pressure", "npsh", "suction", "implosion", "impeller"],
        "The phenomenon is cavitation: when local static pressure at the pump suction eye falls below fluid vapor pressure (NPSHa < NPSHr), vapor bubbles form and violently implode as they move into higher-pressure impeller zones, eroding metal. Remedies: lower pump elevation / use flooded suction, reduce suction pipe friction losses & bends, reduce fluid temperature, or throttle discharge—not suction.",
        roles=["Mechanical Design Engineer", "Manufacturing Engineer", "Production Engineer"],
    ),
    # ---------------- CSE / IT / AIML ----------------
    _num_q(
        "CSE",
        "Data Structures and Algorithms",
        "Binary Search Steps",
        "beginner",
        "What is the maximum number of comparisons required by Binary Search to locate an element (or confirm absence) in a sorted array of 1,024 elements? (Nearest integer ceil(log2(N)+1) or log2(1024)=10 -> enter 10 or 11; exact log2(1024) = 10)",
        10.0,
        1.0,
        "comparisons",
        "Each step halves the search interval: log2(1024) = 10 (up to 10-11 comparisons depending on loop termination check).",
        roles=["Software Developer", "Java Developer", "Python Developer", "Software Engineer"],
    ),
    _num_q(
        "CSE",
        "Computer Networks",
        "IPv4 Subnet Hosts",
        "intermediate",
        "How many usable host IPv4 addresses are available in a /26 IPv4 subnet (after excluding network and broadcast addresses)?",
        62.0,
        0.0,
        "hosts",
        "A /26 mask leaves 32 - 26 = 6 host bits. Usable hosts = 2^6 - 2 = 64 - 2 = 62.",
        roles=["Network Engineer", "Cloud Engineer", "DevOps Engineer", "Backend Developer"],
    ),
    _num_q(
        "AIML",
        "Data Science & Statistics",
        "F1 Score Calculation",
        "intermediate",
        "A binary classifier achieves Precision = 0.80 and Recall = 0.60 on validation data. Compute its F1 Score (give decimal rounded to 2 decimal places).",
        0.69,
        0.02,
        "score",
        "F1 = 2 * P * R / (P + R) = 2 * 0.80 * 0.60 / (0.80 + 0.60) = 0.96 / 1.40 = 0.6857 ~ 0.69.",
        roles=["Data Scientist", "Data Analyst", "AI/ML Engineer", "Machine Learning Engineer"],
    ),
    _wrt_q(
        "CSE",
        "Database Management Systems",
        "SQL Indexing & Query Optimization",
        "intermediate",
        "An orders table with 10 million rows slows down dramatically on `SELECT * FROM orders WHERE customer_id = ? ORDER BY created_at DESC LIMIT 20`. Explain why a full table scan occurs and how a composite index solves it, including one trade-off of over-indexing.",
        ["composite index", "full table scan", "write", "b-tree", "sort", "storage"],
        "Without an index, the engine performs an O(N) full scan and external sort. Creating a composite B-Tree index on (customer_id, created_at DESC) lets the engine jump directly to the customer's rows already sorted by timestamp and stop after 20 rows. Trade-off: each additional index slows INSERT/UPDATE/DELETE writes and increases disk/RAM footprint.",
        roles=["Software Developer", "Java Developer", "Backend Developer", "Database Developer", "Data Analyst"],
        programming_required=True,
    ),
    _wrt_q(
        "IT",
        "Cloud Computing",
        "API Idempotency & Fault Tolerance",
        "intermediate",
        "A payment or enrollment microservice occasionally processes duplicate requests when mobile clients retry on slow networks. Design an idempotent REST API mechanism explaining request keys, persistence, and status handling.",
        ["idempotency", "key", "unique", "retry", "transaction", "cache"],
        "Require clients to send an Idempotency-Key (UUID) header per logical operation. Store (user_id, idempotency_key) with a unique database constraint; on initial execution store the serialized outcome atomically, and on retries with the same key return the stored response instead of re-executing side effects.",
        roles=["Backend Developer", "Full Stack Developer", "Cloud Engineer", "Software Developer"],
        programming_required=True,
    ),
    _num_q(
        "CSE",
        "Operating Systems",
        "Page Table Memory Size",
        "intermediate",
        "A system uses 32-bit virtual addresses with 4 KB (2^12 bytes) page size and 4 bytes per page table entry. What is the maximum number of entries in a single-level page table (as a power-of-2 integer)? Hint: 2^20 = 1048576.",
        1048576.0,
        0.0,
        "entries",
        "32 - 12 = 20 virtual page number bits -> 2^20 = 1,048,576 page table entries.",
        roles=["Software Engineer", "Software Developer", "Backend Developer"],
    ),
    _num_q(
        "CSE",
        "Python and Java problem-solving",
        "Hash Table Load Factor",
        "beginner",
        "A hash table has 50 bucket slots and currently stores 35 keys. Calculate its load factor (alpha) as a decimal.",
        0.7,
        0.01,
        "ratio",
        "Load factor alpha = n / m = 35 / 50 = 0.70.",
        roles=["Software Developer", "Java Developer", "Python Developer", "Software Engineer"],
    ),
    # ---------------- GENERAL / FOUNDATION (INCOMPLETE PROFILE SAFE PATH) ----------------
    _num_q(
        "COMMON",
        "Applied Quantitative Calculations",
        "Engineering Yield & Percentage",
        "beginner",
        "A manufacturing line produces 500 units per shift. On Tuesday, 20 units failed quality inspection. Calculate the first-pass yield percentage (%).",
        96.0,
        0.1,
        "%",
        "Passed units = 500 - 20 = 480. Yield = (480 / 500) * 100 = 96.0%.",
        roles=[],
    ),
    _wrt_q(
        "COMMON",
        "Technical Case Analysis",
        "Root Cause Problem Solving",
        "beginner",
        "A project team discovers that field defects doubled right after switching suppliers to reduce material cost by 10%. Describe a structured root-cause engineering evaluation framework to decide whether to revert or qualify the new supplier.",
        ["root cause", "cost", "inspection", "quality", "testing", "trade-off"],
        "Evaluate total cost of quality (scrap, rework, warranty claims vs 10% savings), inspect incoming batch tolerances against specification sheets, perform controlled A/B sample testing, conduct a 5-Whys / Fishbone root cause review, and enforce corrective acceptance criteria before deciding.",
        roles=[],
    ),
    _num_q(
        "COMMON",
        "Applied Quantitative Calculations",
        "Project Schedule Buffer",
        "intermediate",
        "A technical project consists of 3 sequential milestone tasks taking 12 days, 18 days, and 10 days respectively. Management mandates a 15% contingency buffer on the total critical path duration. Calculate the total planned project duration (in days).",
        46.0,
        0.2,
        "days",
        "Base critical path = 12 + 18 + 10 = 40 days. With 15% buffer: 40 * 1.15 = 46.0 days.",
        roles=[],
    ),
    _num_q(
        "COMMON",
        "Engineering Problem Solving",
        "Break-Even Output Volume",
        "intermediate",
        "An engineering workshop incurs fixed monthly tooling setup costs of Rs. 60,000. Each fabricated component costs Rs. 150 in variable materials/labor and sells for Rs. 250. Calculate the break-even production quantity (in units).",
        600.0,
        1.0,
        "units",
        "Contribution margin per unit = 250 - 150 = Rs. 100. Break-even units = 60,000 / 100 = 600 units.",
        roles=[],
    ),
    _wrt_q(
        "COMMON",
        "Engineering Problem Solving",
        "Technical Risk Mitigation",
        "intermediate",
        "Your team must deploy a critical operational system upgrade with zero tolerance for unrecoverable data loss or extended downtime. Outline the validation, rollback, and monitoring controls you would enforce prior to sign-off.",
        ["backup", "rollback", "staging", "testing", "monitoring", "checklist"],
        "Verify a tested backup before cutover, run staging dry-runs with load validation, define explicit automated health metrics/alerts, prepare a tested single-step rollback procedure, and conduct phased rollout sign-off.",
        roles=[],
    ),
    _wrt_q(
        "COMMON",
        "Technical Case Analysis",
        "Capacity Bottleneck Optimization",
        "advanced",
        "An engineering workflow experiences a 3x queue delay at Step B while Steps A and C operate at 40% utilization. Propose a quantitative diagnosis and improvement plan using bottleneck theory.",
        ["bottleneck", "throughput", "cycle time", "utilization", "parallel", "buffer"],
        "Measure cycle time, WIP, and defect rework at Step B (the constraint); offload non-value tasks from Step B, standardize handoff batch sizes, add parallel capacity or automation at Step B, and throttle upstream Step A release to match Step B throughput.",
        roles=[],
    ),
]


DAILY_QUIZ_BANK: list[dict[str, Any]] = [
    # ---------------- CE BRANCH QUIZZES ----------------
    _mcq("branch", "CE", "Building Materials", "Cement Hydration", "easy", "Which Bogue's compound is primarily responsible for the early strength (first 7 days) of Ordinary Portland Cement?", ["C3S (Tricalcium Silicate)", "C2S (Dicalcium Silicate)", "C4AF (Tetracalcium Aluminoferrite)", "Gypsum"], "C3S (Tricalcium Silicate)", "C3S hydrates rapidly and develops most of the early 7-day strength, whereas C2S contributes later strength."),
    _mcq("branch", "CE", "Building Materials", "Aggregate Testing", "medium", "Which test measures the resistance of coarse aggregate to sudden shock or impact?", ["Aggregate Impact Value test", "Los Angeles Abrasion test", "Flakiness Index test", "Soundness test"], "Aggregate Impact Value test", "Aggregate Impact Value quantifies toughness against sudden shock, whereas Los Angeles measures abrasion resistance."),
    _mcq("branch", "CE", "Surveying", "Chain & Compass Surveying", "easy", "The horizontal angle measured clockwise from the true meridian to a survey line is called its:", ["True Bearing (Azimuth)", "Magnetic Declination", "Dip", "Back Bearing"], "True Bearing (Azimuth)", "True bearing is measured clockwise from true north (meridian)."),
    _mcq("branch", "CE", "Surveying", "Total Station", "medium", "In a closed traverse of N sides, the sum of measured interior angles should theoretically equal:", ["(2N - 4) * 90 deg", "(2N + 4) * 90 deg", "N * 180 deg", "(N - 1) * 90 deg"], "(2N - 4) * 90 deg", "Sum of interior angles of an N-sided polygon is (N - 2) * 180 = (2N - 4) * 90 degrees."),
    _mcq("branch", "CE", "Structural Engineering", "Reinforced Concrete", "medium", "In limit state design (IS 456), reinforced concrete beams are normally designed as:", ["Under-reinforced sections", "Over-reinforced sections", "Unreinforced sections", "Zero-ductility sections"], "Under-reinforced sections", "Under-reinforced sections ensure steel yields before concrete crushes, providing ductile warning prior to failure."),
    _mcq("branch", "CE", "Geotechnical Engineering", "Atterberg Limits", "medium", "Plasticity Index (PI) of a fine-grained soil is defined as:", ["Liquid Limit minus Plastic Limit (LL - PL)", "Plastic Limit minus Shrinkage Limit", "Liquidity Index times Void Ratio", "Specific Gravity divided by Porosity"], "Liquid Limit minus Plastic Limit (LL - PL)", "PI = LL - PL measures the moisture content range over which soil behaves plastically."),
    _mcq("branch", "CE", "Transportation Engineering", "Highway Geometry", "hard", "Super-elevation on horizontal highway curves primarily counteracts:", ["Centrifugal force pulling vehicles outward", "Longitudinal braking friction", "Thermal pavement expansion", "Air drag at high speed"], "Centrifugal force pulling vehicles outward", "Banking the outer edge provides a horizontal component of weight/normal reaction opposing centrifugal force."),
    _mcq("branch", "CE", "Environmental Engineering", "Wastewater Treatment", "easy", "BOD5 of a wastewater sample measures oxygen consumed by microorganisms over:", ["5 days at 20 deg C", "24 hours at 37 deg C", "10 days at 4 deg C", "2 hours under UV light"], "5 days at 20 deg C", "Standard 5-day Biochemical Oxygen Demand is incubated at 20 deg C in the dark."),
    _mcq("branch", "CE", "Construction Management", "Critical Path Method", "medium", "Activities lying on the Critical Path of a project network always have:", ["Zero total float", "Maximum slack time", "Negative duration", "Unlimited crashing cost"], "Zero total float", "Any delay to a critical path activity directly delays the overall project completion date."),

    # ---------------- EEE BRANCH QUIZZES ----------------
    _mcq("branch", "EEE", "Electrical Machines", "Transformers", "easy", "Why is the core of a power transformer laminated using thin silicon steel sheets?", ["To minimize eddy current and hysteresis losses", "To increase leakage reactance", "To eliminate copper winding resistance", "To raise operating frequency"], "To minimize eddy current and hysteresis losses", "Silicon steel reduces hysteresis loss, and thin insulated laminations break eddy current paths."),
    _mcq("branch", "EEE", "Electrical Machines", "Induction Motors", "medium", "When an induction motor operates at synchronous speed, the slip s equals:", ["0", "1", "0.5", "-1"], "0", "Slip s = (N_s - N_r) / N_s; when N_r = N_s, s = 0 and no rotor EMF is induced."),
    _mcq("branch", "EEE", "Power Systems", "Fault Analysis", "medium", "Which fault occurs most frequently on overhead three-phase transmission lines?", ["Single line-to-ground (L-G) fault", "Three-phase symmetrical (L-L-L) fault", "Double line-to-ground fault", "Line-to-line fault"], "Single line-to-ground (L-G) fault", "Over 70% of overhead line faults are L-G faults caused by lightning, tree contact, or insulator flashover."),
    _mcq("branch", "EEE", "Power Electronics", "Converters", "medium", "A four-quadrant chopper (or dual converter) allows controlling a DC motor in:", ["Forward/reverse motoring and forward/reverse braking", "Only forward motoring", "Only AC synchronous mode", "Zero-voltage isolation only"], "Forward/reverse motoring and forward/reverse braking", "Both voltage polarity and current direction can reverse across all four V-I quadrants."),
    _mcq("branch", "EEE", "Circuit Theory", "Thevenin Theorem", "easy", "To compute Thevenin equivalent resistance R_th of a circuit with only independent sources:", ["Short independent voltage sources and open independent current sources", "Open voltage sources and short current sources", "Double all source magnitudes", "Disconnect the load only without zeroing sources"], "Short independent voltage sources and open independent current sources", "Setting independent V=0 means a short circuit; setting I=0 means an open circuit."),
    _mcq("branch", "EEE", "Control Systems", "Stability", "hard", "For a linear time-invariant system to be BIBO stable, all closed-loop poles must lie strictly in the:", ["Left half of the s-plane", "Right half of the s-plane", "Imaginary j-omega axis", "Origin s = 0"], "Left half of the s-plane", "Negative real parts ensure impulse response decays exponentially over time."),
    _mcq("branch", "EEE", "Measurements and Instrumentation", "Wattmeter", "medium", "In the two-wattmeter method for balanced 3-phase power measurement, at 0.5 lagging power factor one wattmeter reads:", ["Zero", "Half of total power", "Negative full-scale", "Infinite"], "Zero", "At PF = cos(60 deg) = 0.5, phi = 60 deg, so W2 = V_L I_L cos(30 + 60) = 0."),
    _mcq("branch", "EEE", "Renewable Energy", "Solar PV", "easy", "Maximum Power Point Tracking (MPPT) in a solar PV inverter continuously adjusts operating voltage/current so the array delivers:", ["Maximum possible instantaneous power under changing irradiance and temperature", "Constant 12 V DC output directly to the grid", "Reactive power only", "Zero DC link ripple without capacitors"], "Maximum possible instantaneous power under changing irradiance and temperature", "MPPT tracks the knee point of the PV I-V curve where V*I is maximized."),

    # ---------------- ECE BRANCH QUIZZES ----------------
    _mcq("branch", "ECE", "Digital Electronics", "Logic Gates", "easy", "Which pair of logic gates are known as universal gates because any Boolean function can be built from either alone?", ["NAND and NOR", "AND and OR", "XOR and XNOR", "NOT and Buffer"], "NAND and NOR", "NAND and NOR are functionally complete."),
    _mcq("branch", "ECE", "Digital Electronics", "Sequential Logic", "medium", "A modulus-16 synchronous ripple counter requires how many flip-flops at minimum?", ["4 flip-flops", "8 flip-flops", "16 flip-flops", "2 flip-flops"], "4 flip-flops", "N flip-flops provide up to 2^N states; 2^4 = 16 states."),
    _mcq("branch", "ECE", "Analog Electronics", "Op-Amp", "easy", "An ideal operational amplifier has:", ["Infinite input impedance, zero output impedance, and infinite open-loop gain", "Zero input impedance and infinite output impedance", "Unity open-loop gain", "Zero slew rate"], "Infinite input impedance, zero output impedance, and infinite open-loop gain", "Ideal op-amps draw zero input current and drive loads cleanly with infinite open-loop differential gain."),
    _mcq("branch", "ECE", "Communication Systems", "Modulation", "medium", "Compared to standard AM (DSB-FC), Frequency Modulation (FM) generally offers:", ["Superior noise immunity at the cost of wider bandwidth", "Zero carrier power", "Half the bandwidth of SSB", "No requirement for modulation index"], "Superior noise immunity at the cost of wider bandwidth", "Information resides in frequency/phase variations, allowing amplitude limiters to reject additive amplitude noise."),
    _mcq("branch", "ECE", "Microprocessors", "Architecture", "medium", "In Harvard microcontroller architecture (e.g., AVR / Cortex-M buses), program memory and data memory use:", ["Separate buses allowing simultaneous instruction fetch and data access", "A single shared slow serial pin", "Only external magnetic storage", "No ALU connection"], "Separate buses allowing simultaneous instruction fetch and data access", "Separate instruction and data paths remove the Von Neumann bus bottleneck."),
    _mcq("branch", "ECE", "VLSI", "CMOS", "hard", "Static power dissipation in an ideal static CMOS inverter during steady logic high or low output is approximately:", ["Zero (only subthreshold/gate leakage flows)", "Equal to dynamic CV^2f", "Constant 50% of Vdd*I_short", "Infinite at low clock frequencies"], "Zero (only subthreshold/gate leakage flows)", "Either the PMOS pull-up or NMOS pull-down is off in steady state, blocking direct Vdd-to-GND DC current."),
    _mcq("branch", "ECE", "Signal Processing", "Fourier Analysis", "medium", "The Fast Fourier Transform (FFT) reduces the complexity of computing an N-point DFT from O(N^2) to:", ["O(N log N)", "O(N)", "O(log N)", "O(2^N)"], "O(N log N)", "Divide-and-conquer radix-2 butterfly stages compute an N-point DFT in O(N log2 N) operations."),
    _mcq("branch", "ECE", "Embedded Systems", "Communication Protocols", "easy", "Which serial communication protocol uses two open-drain lines (SDA and SCL) with device addressing?", ["I2C", "SPI", "UART", "Parallel ISA"], "I2C", "I2C uses SDA (data) and SCL (clock) with 7-bit or 10-bit peripheral addressing."),

    # ---------------- ME BRANCH QUIZZES ----------------
    _mcq("branch", "ME", "Thermodynamics", "Laws of Thermodynamics", "easy", "Which thermodynamic property remains constant during a throttling (Joule-Thomson) expansion of an ideal/steady adiabatic valve?", ["Enthalpy (h)", "Entropy (s)", "Pressure (P)", "Specific volume (v)"], "Enthalpy (h)", "Steady adiabatic throttling with no shaft work is isenthalpic (h1 = h2)."),
    _mcq("branch", "ME", "Fluid Mechanics", "Dimensionless Numbers", "easy", "Reynolds number is the ratio of:", ["Inertial forces to viscous forces", "Viscous forces to surface tension forces", "Pressure forces to gravity forces", "Elastic forces to inertial forces"], "Inertial forces to viscous forces", "Re = (rho * V * D) / mu determines laminar vs turbulent flow regimes."),
    _mcq("branch", "ME", "Manufacturing Technology", "Metal Cutting", "medium", "In orthogonal machining, a built-up edge (BUE) forms most commonly when machining:", ["Ductile materials at relatively low cutting speeds", "Brittle ceramics at ultra-high speeds", "Diamond tools on glass", "Polymers with cryogenic cooling"], "Ductile materials at relatively low cutting speeds", "High friction and low cutting speed weld ductile chip layers onto the tool rake face."),
    _mcq("branch", "ME", "Machine Design", "Failure Theories", "hard", "For ductile materials under combined static loading, which failure theory closely matches experimental yield results?", ["Distortion Energy Theory (Von Mises)", "Maximum Principal Stress Theory (Rankine)", "Zero Strain Theory", "Griffith Brittle Fracture Theory"], "Distortion Energy Theory (Von Mises)", "Von Mises criterion accurately predicts yielding in ductile metals."),
    _mcq("branch", "ME", "Engineering Mechanics", "Beams & Trusses", "easy", "A point along a beam where the bending moment changes sign (becomes zero) is called:", ["Point of contraflexure (inflection)", "Neutral centroid", "Principal shear center", "Plastic hinge"], "Point of contraflexure (inflection)", "Curvature reverses at the point where bending moment passes through zero."),
    _mcq("branch", "ME", "Heat Transfer", "Radiation", "medium", "According to the Stefan-Boltzmann law, blackbody emissive power is proportional to absolute temperature raised to:", ["T^4", "T^2", "T^1", "T^0.5"], "T^4", "E_b = sigma * T^4 where T is in Kelvin."),
    _mcq("branch", "ME", "CAD/CAM", "CNC Machining", "easy", "In standard CNC G-code programming, G02 and G03 commands represent:", ["Circular interpolation clockwise and counterclockwise", "Spindle stop and coolant off", "Tool change and home return", "Linear rapid traverse only"], "Circular interpolation clockwise and counterclockwise", "G02 commands clockwise arcs and G03 commands counterclockwise arcs."),
    _mcq("branch", "ME", "Strength of Materials", "Columns & Buckling", "medium", "Euler's critical buckling load for a long slender column depends inversely on the square of its:", ["Effective length (L_e)", "Young's modulus (E)", "Moment of inertia (I)", "Cross-sectional area (A)"], "Effective length (L_e)", "Euler buckling load P_cr = (pi^2 * E * I) / (L_e^2)."),

    # ---------------- CSE / IT / AIML BRANCH QUIZZES ----------------
    _mcq("branch", "CSE", "Programming Fundamentals", "Java Loops", "easy", "Which Java loop guarantees its body executes at least once before checking the condition?", ["for", "while", "do-while", "enhanced for"], "do-while", "A do-while loop evaluates the condition after running the loop body.", roles=["Java Developer", "Software Developer"], programming_required=True),
    _mcq("branch", "CSE", "Programming Fundamentals", "Java Loops", "medium", "Output Prediction: What prints for `int s=0; for(int i=1;i<=4;i++){ if(i==3) continue; s+=i; } System.out.println(s);`?", ["7", "10", "6", "4"], "7", "i=1 (+1), i=2 (+2), i=3 skipped, i=4 (+4) => 1+2+4 = 7.", roles=["Java Developer", "Software Developer"], programming_required=True),
    _mcq("branch", "CSE", "Programming Fundamentals", "Python", "easy", "In Python, which built-in data structure is immutable and safe to use as a dictionary key if its elements are immutable?", ["list", "set", "tuple", "dict"], "tuple", "Tuples are immutable and hashable when their contained elements are hashable.", roles=["Python Developer", "Software Developer"], programming_required=True),
    _mcq("branch", "CSE", "Web Technologies", "REST APIs", "medium", "Which HTTP status code best represents a newly created resource in FastAPI?", ["200", "201", "204", "409"], "201", "201 Created signals successful resource creation.", roles=["Backend Developer", "Full Stack Developer"]),
    _mcq("branch", "CSE", "Data Structures and Algorithms", "Heaps", "medium", "What is the worst-case time complexity of inserting an element into a binary heap of size N?", ["O(log N)", "O(1)", "O(N)", "O(N log N)"], "O(log N)", "Appending at the bottom and sifting up swaps at most the tree height O(log N).", roles=["Software Developer", "Java Developer", "Python Developer"], programming_required=True),
    _mcq("branch", "CSE", "DBMS", "Normalization", "medium", "A relation in 2NF is in Third Normal Form (3NF) when it has no:", ["Transitive functional dependencies of non-prime attributes on a candidate key", "Primary key columns", "Atomic attributes", "Foreign key constraints"], "Transitive functional dependencies of non-prime attributes on a candidate key", "3NF eliminates transitive dependencies where non-key attributes depend on other non-key attributes.", roles=["Backend Developer", "Database Developer", "Software Developer"]),
    _mcq("branch", "CSE", "Operating Systems", "Deadlocks", "medium", "Which four Coffman conditions must all hold simultaneously for a deadlock to occur?", ["Mutual exclusion, Hold and wait, No preemption, Circular wait", "Starvation, Paging, Swapping, Interrupts", "Scheduling, Forking, Signals, Caching", "Locking, Semaphores, Threads, Mutex"], "Mutual exclusion, Hold and wait, No preemption, Circular wait", "Breaking any one of the four Coffman conditions prevents deadlock."),
    _mcq("branch", "CSE", "Computer Networks", "TCP/IP", "easy", "Which transport protocol provides connection-oriented, reliable, ordered byte-stream delivery with congestion control?", ["TCP", "UDP", "ICMP", "ARP"], "TCP", "TCP uses sequence numbers, ACKs, and congestion windows for reliable ordered delivery."),
    _mcq("branch", "CSE", "Software Engineering", "Testing", "easy", "Testing individual functions or classes in isolation with mocked dependencies is called:", ["Unit Testing", "Stress Testing", "Acceptance Testing", "Penetration Testing"], "Unit Testing", "Unit tests verify small units in isolation."),
    _mcq("branch", "IT", "Web Technologies", "HTTP Security", "medium", "Which HTTP response header instructs browsers not to guess MIME types and helps mitigate MIME-sniffing attacks?", ["X-Content-Type-Options: nosniff", "Access-Control-Allow-Origin: *", "Keep-Alive", "ETag"], "X-Content-Type-Options: nosniff", "`nosniff` enforces strict declared Content-Type handling."),
    _mcq("branch", "IT", "Cloud Computing", "Containers", "easy", "What is a primary benefit of packaging a backend service in a Docker container?", ["Consistent runtime dependencies across development, testing, and production", "Eliminates all network latency automatically", "Replaces SQL databases", "Bypasses TLS encryption"], "Consistent runtime dependencies across development, testing, and production", "Containers bundle binaries and libraries into portable runtime images."),
    _mcq("branch", "IT", "Cybersecurity", "Authentication", "medium", "Why should application backends hash user passwords with bcrypt or Argon2 rather than plain SHA-256?", ["Adaptive work factors and per-password salts resist brute-force and rainbow table attacks", "SHA-256 cannot hash strings", "Bcrypt makes passwords recoverable", "Argon2 disables HTTPS"], "Adaptive work factors and per-password salts resist brute-force and rainbow table attacks", "Slow salted KDFs drastically raise offline cracking cost."),
    _mcq("branch", "IT", "DBMS", "SQL Indexing", "medium", "Which SQL JOIN returns all rows from the left table and matching rows from the right table, with NULLs where unmatched?", ["LEFT JOIN", "INNER JOIN", "CROSS JOIN", "EXCEPT"], "LEFT JOIN", "LEFT JOIN preserves every row from the left table.", programming_required=True),
    _mcq("branch", "IT", "Data Analytics", "Data Cleaning", "easy", "Which measure of central tendency is least distorted by extreme high or low outliers?", ["Median", "Arithmetic Mean", "Range", "Sum"], "Median", "The median depends on rank order rather than outlier magnitudes."),
    _mcq("branch", "AIML", "Machine Learning", "Regularization", "medium", "L1 (Lasso) regularization tends to produce sparse models because its penalty term:", ["Drives smaller weights exactly to zero", "Squares every weight", "Removes all bias terms", "Always increases tree depth"], "Drives smaller weights exactly to zero", "The absolute-value L1 diamond geometry intersects coordinate axes, zeroing irrelevant features."),
    _mcq("branch", "AIML", "Data Science & Statistics", "Cross-Validation", "easy", "Why should feature scaling (fit on mean/variance) be computed ONLY on the training fold and then applied to validation data?", ["To prevent data leakage from validation samples into training preprocessing", "To double dataset size", "To remove class labels", "To increase overfitting"], "To prevent data leakage from validation samples into training preprocessing", "Computing statistics across validation/test rows leaks future distribution info into model training."),
    _mcq("branch", "AIML", "Deep Learning", "Activation Functions", "easy", "Why is ReLU widely used in hidden layers of deep neural networks instead of Sigmoid?", ["It avoids vanishing gradients for positive activations and computes quickly", "It outputs probabilities summing to 1", "It makes all weights negative", "It requires zero matrix multiplication"], "It avoids vanishing gradients for positive activations and computes quickly", "ReLU(x)=max(0,x) has derivative 1 for x>0, mitigating vanishing gradients."),
    _mcq("branch", "AIML", "Machine Learning", "Class Imbalance", "medium", "When evaluating a fraud-detection classifier on a 99% negative vs 1% positive dataset, which metrics are far more informative than raw accuracy?", ["Precision, Recall, F1-score, and PR-AUC", "Mean Squared Error only", "Training time in seconds", "Number of CSV columns"], "Precision, Recall, F1-score, and PR-AUC", "A trivial all-negative classifier achieves 99% accuracy but 0% fraud recall."),
    _mcq("branch", "AIML", "Artificial Intelligence", "Gradient Descent", "medium", "Setting the learning rate too high in gradient descent typically causes:", ["Loss oscillation or divergence instead of smooth convergence", "Zero weight updates", "Guaranteed global minimum in 1 step", "Automatic dataset balancing"], "Loss oscillation or divergence instead of smooth convergence", "Oversized steps overshoot the minimum valley."),

    # ---------------- COMMON QUIZZES (AVAILABLE ACROSS ALL BRANCHES) ----------------
    _mcq("common", "COMMON", "Quantitative Aptitude", "Time & Work", "easy", "If A can complete a project task in 12 days and B can complete it in 24 days, how many days will they take working together?", ["8 days", "6 days", "9 days", "10 days"], "8 days", "Combined rate = 1/12 + 1/24 = 3/24 = 1/8 per day -> 8 days."),
    _mcq("common", "COMMON", "Quantitative Aptitude", "Percentages", "medium", "A component's price increases by 25% and is later discounted by 20%. What is the net percentage change in price?", ["0% (No net change)", "+5%", "-5%", "+4%"], "0% (No net change)", "100 * 1.25 * 0.80 = 100 -> 0% net change."),
    _mcq("common", "COMMON", "Quantitative Aptitude", "Speed & Distance", "medium", "A train 150 m long passes a signal pole in 10 seconds. What is its speed in km/h?", ["54 km/h", "45 km/h", "60 km/h", "36 km/h"], "54 km/h", "Speed = 150/10 = 15 m/s. Converting: 15 * (18/5) = 54 km/h."),
    _mcq("common", "COMMON", "Logical Reasoning", "Number Series", "easy", "Find the next number in the series: 3, 7, 15, 31, 63, ?", ["127", "125", "128", "95"], "127", "Each term is (previous * 2) + 1: 63 * 2 + 1 = 127."),
    _mcq("common", "COMMON", "Logical Reasoning", "Syllogisms", "medium", "Statements: All engineers are problem solvers. Some problem solvers are mentors. Conclusion: Does it follow with certainty that all engineers are mentors?", ["No, it does not necessarily follow", "Yes, always true", "Only if no mentors exist", "Cannot compare sets"], "No, it does not necessarily follow", "The subset 'engineers' inside 'problem solvers' might not overlap 'mentors'."),
    _mcq("common", "COMMON", "Verbal Ability", "Synonyms & Precision", "easy", "Choose the word closest in meaning to 'MITIGATE':", ["Alleviate / Reduce severity", "Aggravate", "Ignore", "Fabricate"], "Alleviate / Reduce severity", "Mitigate means to make less severe or painful."),
    _mcq("common", "COMMON", "English Grammar", "Subject-Verb Agreement", "easy", "Select the grammatically correct sentence:", ["Neither the manager nor the engineers were informed about the delay.", "Neither the manager nor the engineers was informed about the delay.", "Neither the manager or the engineers were inform about the delay.", "Neither the manager nor the engineer were informed."], "Neither the manager nor the engineers were informed about the delay.", "With 'neither...nor', the verb agrees with the nearer subject ('engineers' -> 'were')."),
    _mcq("common", "COMMON", "English Communication", "Professional Writing", "easy", "When escalating a blocked technical dependency via email, which subject line is clearest and most actionable?", ["[Action Needed] API Credentials Blocked — Impact on Friday Release", "Urgent help please", "Hi", "Something is broken again"], "[Action Needed] API Credentials Blocked — Impact on Friday Release", "Effective workplace emails state action needed, exact blocker, and schedule impact clearly."),
    _mcq("common", "COMMON", "Problem Solving", "Root Cause Analysis", "medium", "During production troubleshooting, changing three configuration settings simultaneously and observing recovery is discouraged because:", ["You cannot isolate which single change fixed the issue or introduced side effects", "Configuration files forbid editing", "It always triples server speed", "Logs delete automatically"], "You cannot isolate which single change fixed the issue or introduced side effects", "Controlled single-variable changes establish true cause and effect."),
    _mcq("common", "COMMON", "Analytical Thinking", "Data Interpretation", "medium", "If Defect Rate drops from 4% to 2% while monthly output doubles from 1,000 to 2,000 units, how does total defective unit count change?", ["Remains the same (40 units)", "Drops by half (20 units)", "Doubles (80 units)", "Drops to zero"], "Remains the same (40 units)", "Before: 4% of 1000 = 40. After: 2% of 2000 = 40 defective units."),
    _mcq("common", "COMMON", "Workplace Communication", "Stakeholder Updates", "easy", "When you realize a deadline will slip by two days, what is the best professional practice?", ["Communicate early with revised ETA, root cause, and mitigation options", "Wait until after the deadline passes", "Hide progress until asked", "Blame adjacent teams publicly"], "Communicate early with revised ETA, root cause, and mitigation options", "Proactive transparency allows stakeholders to adjust downstream schedules cleanly."),
    _mcq("common", "COMMON", "Interview Preparation", "STAR Method", "easy", "In behavioral interviews, what does the STAR framework stand for?", ["Situation, Task, Action, Result", "Strategy, Time, Analysis, Review", "Skill, Target, Achievement, Role", "Summary, Theory, Approach, Report"], "Situation, Task, Action, Result", "STAR structures behavioral answers around context, personal ownership, steps taken, and measurable outcome."),
    _mcq("common", "COMMON", "General Career Readiness", "Continuous Upskilling", "easy", "Before applying for a target role outside your academic branch, the strongest strategy is to:", ["Identify required role skills, build verifiable practical projects/assessments, and bridge key skill gaps", "Conceal your actual branch on resumes", "Ignore domain fundamentals", "Apply blindly without portfolio evidence"], "Identify required role skills, build verifiable practical projects/assessments, and bridge key skill gaps", "Cross-branch transitions succeed when backed by mapped skills and practical work."),
]


def _get_or_create_practical_bank_container(db: Session) -> Assessment:
    container = (
        db.query(Assessment)
        .filter(Assessment.assessment_mode == "question_bank")
        .order_by(Assessment.id.asc())
        .first()
    )
    if container:
        return container
    container = Assessment(
        title="CareerPilot Practical Question Bank",
        description="System repository for reusable branch-wise practical questions.",
        difficulty="intermediate",
        assessment_mode="question_bank",
        is_published=False,
    )
    db.add(container)
    db.flush()
    return container


def _get_or_create_quiz_bank_container(db: Session) -> Quiz:
    container = (
        db.query(Quiz)
        .filter(Quiz.quiz_type == "question_bank")
        .order_by(Quiz.id.asc())
        .first()
    )
    if container:
        return container
    owner = db.query(User).order_by(User.id.asc()).first()
    if owner is None:
        raise RuntimeError("Cannot seed quiz question bank before at least one user exists.")
    container = Quiz(
        user_id=owner.id,
        title="CareerPilot Daily Quiz Question Bank",
        topic="General",
        difficulty="medium",
        quiz_type="question_bank",
        category="common",
        scheduled_date=date.today(),
        status="bank",
    )
    db.add(container)
    db.flush()
    return container


def ensure_branch_question_banks_seeded(db: Session) -> None:
    """Idempotently populate curated practical & quiz question banks across engineering branches and common topics."""
    bind = db.get_bind()
    bind_id = id(bind) if bind is not None else 0
    if settings.APP_ENV != "test" and bind_id in _BANK_SEEDED_ENGINE_IDS:
        return

    practical_exists = db.query(AssessmentQuestion.id).filter(AssessmentQuestion.is_bank_item.is_(True)).first()
    quiz_exists = db.query(QuizQuestion.id).filter(QuizQuestion.is_bank_item.is_(True)).first()

    dirty = False
    if practical_exists is None:
        p_container = _get_or_create_practical_bank_container(db)
        for item in PRACTICAL_QUESTION_BANK:
            db.add(
                AssessmentQuestion(
                    assessment_id=p_container.id,
                    question=item["question"],
                    question_type=item["question_type"],
                    difficulty=item["difficulty"],
                    options_json="[]",
                    correct_answer=item["correct_answer"],
                    explanation=item["explanation"],
                    assessment_category="practical",
                    branch_code=item["branch_code"],
                    subject=item["subject"],
                    topic=item["topic"],
                    related_roles_json=json.dumps(item.get("related_roles", [])),
                    answer_format=item["answer_format"],
                    programming_required=bool(item.get("programming_required", False)),
                    unit=item.get("unit"),
                    expected_numeric=item.get("expected_numeric"),
                    tolerance=item.get("tolerance"),
                    rubric_json=json.dumps(item["rubric"]) if item.get("rubric") else None,
                    min_length=item.get("min_length"),
                    max_length=item.get("max_length"),
                    marks=float(item.get("marks", 5.0)),
                    question_source="curated",
                    verification_status="verified",
                    is_active=True,
                    is_bank_item=True,
                )
            )
        dirty = True

    if quiz_exists is None and db.query(User.id).first() is not None:
        q_container = _get_or_create_quiz_bank_container(db)
        for item in DAILY_QUIZ_BANK:
            db.add(
                QuizQuestion(
                    quiz_id=q_container.id,
                    question_format=item["question_format"],
                    difficulty=item["difficulty"],
                    topic=item["topic"],
                    question_text=item["question_text"],
                    options_json=json.dumps(item["options"]),
                    correct_answer=item["correct_answer"],
                    explanation=item["explanation"],
                    is_active=True,
                    branch_code=item["branch_code"],
                    subject=item["subject"],
                    category=item["category"],
                    marks=1.0,
                    negative_marks=0.0,
                    question_source="curated",
                    verification_status="verified",
                    related_roles_json=json.dumps(item.get("related_roles", [])),
                    programming_required=bool(item.get("programming_required", False)),
                    is_bank_item=True,
                )
            )
        dirty = True

    if dirty:
        db.commit()

    if settings.APP_ENV != "test" and bind_id and practical_exists is not None and quiz_exists is not None:
        _BANK_SEEDED_ENGINE_IDS.add(bind_id)
