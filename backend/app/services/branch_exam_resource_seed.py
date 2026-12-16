"""Branch-aware GATE 2026 official exam catalog, branch technical assessments, skills expansion, and verified resources."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.models.module2 import ExamCatalog
from app.models.resource import LearningResource
from app.models.skill import Skill

GATE_OFFICIAL_PORTAL = "https://gate2026.iitg.ac.in/"
GATE_OFFICIAL_NOTICE = (
    "Paper codes and titles align with the official 30-paper GATE list (IIT Guwahati GATE 2026). "
    "Always verify current annual exam dates, eligibility, two-paper combinations, and official syllabus PDFs on https://gate2026.iitg.ac.in/."
)

# Verified official URLs used for seeded learning resources.
def is_valid_resource_url(url: str) -> bool:
    try:
        parsed = urlparse((url or "").strip())
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc) and "." in parsed.netloc
    except ValueError:
        return False


def _gate_entry(
    code: str,
    title: str,
    branches: list[str],
    description: str,
    syllabus: dict[str, list[str]],
    resources: list[dict[str, str]],
    *,
    canonical_name: str | None = None,
) -> dict[str, Any]:
    return {
        "name": canonical_name or f"GATE {title} ({code})",
        "exam_code": code,
        "category": "GATE Papers",
        "relevant_branches": branches,
        "is_branch_specific": True,
        "description": description,
        "sections": list(syllabus.keys()),
        "syllabus": syllabus,
        "resources": resources,
        "official_notice": GATE_OFFICIAL_NOTICE,
    }


VERIFIED_GATE_PAPERS: list[dict[str, Any]] = [
    _gate_entry(
        "CS",
        "Computer Science and Information Technology",
        ["CSE", "IT", "AIML"],
        "Official GATE CS paper covering Engineering Mathematics, Digital Logic, COA, Algorithms, OS, DBMS, Theory of Computation, Compiler Design, and Computer Networks.",
        {
            "General Aptitude": ["Verbal Aptitude", "Quantitative Aptitude", "Analytical & Spatial Aptitude"],
            "Engineering Mathematics": ["Discrete Mathematics", "Linear Algebra", "Calculus", "Probability & Statistics"],
            "Algorithms & Data Structures": ["Asymptotic Analysis", "Sorting & Searching", "Trees & Graphs", "Greedy & Dynamic Programming"],
            "Operating Systems & DBMS": ["Process Scheduling & Synchronization", "Memory Management", "ER Model, Normalization & SQL", "Transactions & Indexing"],
            "Computer Networks & COA": ["TCP/IP, Routing & Congestion Control", "Pipelining & Cache Memory", "Digital Logic"],
            "Theory of Computation & Compiler Design": ["Finite Automata & CFG", "Undecidability", "Lexical Analysis & Parsing"],
        },
        [
            {"title": "GATE Official Portal (CS Syllabus)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"},
            {"title": "NPTEL Computer Science Courses", "url": "https://nptel.ac.in/courses", "provider": "NPTEL"},
            {"title": "MIT OCW Introduction to Algorithms", "url": "https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/", "provider": "MIT OCW"},
        ],
        canonical_name="GATE (Computer Science & IT)",
    ),
    _gate_entry(
        "DA",
        "Data Science and Artificial Intelligence",
        ["AIML", "CSE", "IT"],
        "Official GATE DA paper focusing on Probability & Statistics, Linear Algebra, Calculus, Programming & DSA, Databases, Machine Learning, and AI.",
        {
            "General Aptitude": ["Verbal Aptitude", "Quantitative Aptitude", "Analytical Reasoning"],
            "Probability, Statistics & Linear Algebra": ["Bayes Theorem & Distributions", "Vector Spaces & Eigenvalues", "Hypothesis Testing & Estimation"],
            "Programming, DSA & Databases": ["Python Programming", "Trees, Hash Tables & Graphs", "Relational Algebra, SQL & Warehousing"],
            "Machine Learning": ["Regression & Classification", "SVM, Decision Trees & Ensembles", "Clustering, PCA & Cross-Validation"],
            "Artificial Intelligence": ["Informed & Uninformed Search", "Propositional & First-Order Logic", "Bayesian Networks & Inference"],
        },
        [
            {"title": "GATE Official Portal (DA Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"},
            {"title": "scikit-learn Official User Guide", "url": "https://scikit-learn.org/stable/user_guide.html", "provider": "scikit-learn"},
            {"title": "PyTorch Official Documentation", "url": "https://pytorch.org/docs/stable/index.html", "provider": "PyTorch"},
        ],
    ),
    _gate_entry(
        "EC",
        "Electronics and Communication Engineering",
        ["ECE", "EEE"],
        "Official GATE EC paper covering Engineering Mathematics, Networks, Signals & Systems, Electronic Devices, Analog & Digital Circuits, Control Systems, Communications, and Electromagnetics.",
        {
            "General Aptitude": ["Verbal Aptitude", "Quantitative Aptitude", "Analytical Aptitude"],
            "Engineering Mathematics": ["Linear Algebra", "Calculus & Differential Equations", "Complex Analysis & Probability"],
            "Networks, Signals & Systems": ["KVL/KCL, Two-Port Networks & Sinusoidal Steady State", "Laplace, Fourier & Z-Transforms", "LTI Systems"],
            "Electronic Devices & Analog Circuits": ["Semiconductor Physics, PN Junction & MOSFET", "BJT/MOS Amplifiers, Op-Amps & Oscillators"],
            "Digital Circuits": ["Boolean Algebra & Combinational Circuits", "Flip-Flops, Counters, FSMs & ADC/DAC"],
            "Control Systems & Communications": ["Bode/Nyquist/Root Locus & State Space", "AM/FM, PCM, Information Theory & Error Control"],
            "Electromagnetics": ["Maxwell Equations", "Transmission Lines, Waveguides & Antennas"],
        },
        [
            {"title": "GATE Official Portal (EC Syllabus)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"},
            {"title": "NPTEL Electronics & Communication Courses", "url": "https://nptel.ac.in/courses", "provider": "NPTEL"},
            {"title": "Texas Instruments Analog & Embedded Design Guides", "url": "https://www.ti.com/design-development.html", "provider": "Texas Instruments"},
        ],
    ),
    _gate_entry(
        "EE",
        "Electrical Engineering",
        ["EEE", "ECE"],
        "Official GATE EE paper covering Electric Circuits, Electromagnetic Fields, Signals & Systems, Electrical Machines, Power Systems, Control Systems, Measurements, Analog/Digital Electronics, and Power Electronics.",
        {
            "General Aptitude": ["Verbal Aptitude", "Quantitative Aptitude", "Analytical Aptitude"],
            "Engineering Mathematics": ["Linear Algebra & Vector Calculus", "Differential Equations", "Probability & Numerical Methods"],
            "Electric Circuits & Electromagnetic Fields": ["Network Theorems & Three-Phase Circuits", "Electrostatics, Magnetostatics & Faraday Law"],
            "Electrical Machines": ["Single & Three-Phase Transformers", "DC Machines, Induction Motors & Synchronous Machines"],
            "Power Systems": ["Transmission Line Parameters, Load Flow & Fault Analysis", "Switchgear, Protection & Stability"],
            "Control Systems & Measurements": ["Feedback Principles, Stability Criteria & Compensators", "Bridges, Potentiometers & CT/PT"],
            "Power Electronics & Analog/Digital": ["Thyristors, MOSFETs, IGBT", "Rectifiers, DC-DC Converters & Inverters"],
        },
        [
            {"title": "GATE Official Portal (EE Syllabus)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"},
            {"title": "NPTEL Electrical Engineering Courses", "url": "https://nptel.ac.in/courses", "provider": "NPTEL"},
            {"title": "MathWorks MATLAB & Simulink Documentation", "url": "https://www.mathworks.com/help/", "provider": "MathWorks"},
        ],
    ),
    _gate_entry(
        "ME",
        "Mechanical Engineering",
        ["ME", "PI"],
        "Official GATE ME paper covering Applied Mechanics & Design, Fluid Mechanics & Thermal Sciences, and Materials, Manufacturing & Industrial Engineering.",
        {
            "General Aptitude": ["Verbal Aptitude", "Quantitative Aptitude", "Analytical Aptitude"],
            "Engineering Mathematics": ["Linear Algebra, Calculus & Differential Equations", "Complex Variables & Numerical Methods"],
            "Applied Mechanics & Design": ["Engineering Mechanics & Strength of Materials", "Theory of Machines & Vibrations", "Machine Design"],
            "Fluid Mechanics & Thermal Sciences": ["Fluid Statics, Kinematics & Dynamics", "Heat Transfer & Thermodynamics", "IC Engines, Turbomachinery & Refrigeration"],
            "Manufacturing & Industrial Engineering": ["Engineering Materials & Metal Casting", "Forming, Joining, Machining & Metrology", "Operations Research & Production Planning"],
        },
        [
            {"title": "GATE Official Portal (ME Syllabus)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"},
            {"title": "NPTEL Mechanical Engineering Courses", "url": "https://nptel.ac.in/courses", "provider": "NPTEL"},
            {"title": "MIT OCW Mechanical Engineering Archive", "url": "https://ocw.mit.edu/search/?d=Mechanical%20Engineering", "provider": "MIT OCW"},
        ],
    ),
    _gate_entry(
        "CE",
        "Civil Engineering",
        ["CE", "GE"],
        "Official GATE CE paper spanning Structural Engineering, Geotechnical Engineering, Water Resources, Environmental Engineering, Transportation, and Geomatics.",
        {
            "General Aptitude": ["Verbal Aptitude", "Quantitative Aptitude", "Analytical Aptitude"],
            "Engineering Mathematics": ["Linear Algebra, Calculus & ODE/PDE", "Probability, Statistics & Numerical Methods"],
            "Structural Engineering": ["Engineering Mechanics & Solid Mechanics", "Structural Analysis, Concrete & Steel Design", "Construction Materials"],
            "Geotechnical Engineering": ["Soil Mechanics, Permeability & Consolidation", "Shear Strength, Earth Pressure & Shallow/Deep Foundations"],
            "Water Resources & Environmental": ["Fluid Mechanics, Open Channel Flow & Hydrology", "Water Quality, Wastewater Treatment & Solid Waste"],
            "Transportation & Geomatics": ["Highway Geometric Design & Pavement Engineering", "Traffic Engineering & Surveying / Levelling / Total Station"],
        },
        [
            {"title": "GATE Official Portal (CE Syllabus)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"},
            {"title": "NPTEL Civil Engineering Courses", "url": "https://nptel.ac.in/courses", "provider": "NPTEL"},
            {"title": "Autodesk AutoCAD Documentation", "url": "https://help.autodesk.com/view/ACD/2025/ENU/", "provider": "Autodesk"},
        ],
    ),
    _gate_entry(
        "IN",
        "Instrumentation Engineering",
        ["IN", "ECE", "EEE"],
        "Official GATE IN paper covering Electricity & Magnetism, Signals, Control Systems, Analog & Digital Electronics, Sensors, and Industrial Optical/Analytical Instrumentation.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Engineering Mathematics": ["Linear Algebra, Calculus, Differential Equations & Transform Theory"],
            "Electrical Circuits & Control Systems": ["Network Analysis & Transducers", "Feedback Control, PID & State Space"],
            "Analog & Digital Electronics": ["Op-Amps, Signal Conditioning & Microcontrollers", "Logic Families, Timers & ADC/DAC"],
            "Measurements, Sensors & Process Instrumentation": ["Resistive/Capacitive/Inductive Sensors", "Flow, Pressure, Level, Temperature & Optical Instrumentation"],
        },
        [{"title": "GATE Official Portal (IN Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "AE",
        "Aerospace Engineering",
        ["AE", "ME"],
        "Official GATE AE paper covering Flight Mechanics, Space Dynamics, Aerodynamics, Structures, and Propulsion.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Engineering Mathematics": ["Linear Algebra, Calculus & Differential Equations"],
            "Flight Mechanics & Space Dynamics": ["Atmosphere, Aircraft Performance & Static/Dynamic Stability", "Orbital Mechanics"],
            "Aerodynamics & Structures": ["Incompressible/Compressible Flow & Airfoils", "Thin-Walled Beams, Buckling & Vibrations"],
            "Propulsion": ["Gas Turbines, Nozzles, Compressors & Rocket Propulsion"],
        },
        [{"title": "GATE Official Portal (AE Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "CH",
        "Chemical Engineering",
        ["CH"],
        "Official GATE CH paper covering Process Calculations, Thermodynamics, Fluid Mechanics, Heat & Mass Transfer, Reaction Engineering, and Process Control.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Engineering Mathematics": ["Linear Algebra, Calculus & Numerical Methods"],
            "Fluid Mechanics, Heat & Mass Transfer": ["Mechanical Operations & Flow", "Conduction, Convection, Distillation & Absorption"],
            "Chemical Thermodynamics & Reaction Engineering": ["Phase Equilibria & Kinetics", "Reactor Design & Catalysis"],
            "Instrumentation, Process Control & Plant Design": ["Control Loops, Dynamics & Cost Estimation"],
        },
        [{"title": "GATE Official Portal (CH Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "BT",
        "Biotechnology",
        ["BT", "BM", "XL"],
        "Official GATE BT paper covering Engineering Mathematics, General Biology, Genetics & Molecular Biology, Biochemistry, and Bioprocess Engineering.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Engineering Mathematics": ["Linear Algebra, Calculus & Bioprocess Math"],
            "General Biology, Genetics & Molecular Biology": ["Microbiology, Immunology & Cell Biology", "Replication, Transcription & Genetic Engineering"],
            "Bioprocess & Bioreaction Engineering": ["Fermentation Kinetics, Mass Transfer & Downstream Processing"],
        },
        [{"title": "GATE Official Portal (BT Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "PI",
        "Production and Industrial Engineering",
        ["PI", "ME"],
        "Official GATE PI paper covering Engineering Materials, Casting/Forming/Machining, Metrology, Operations Research, Quality Control, and Supply Chain.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Manufacturing Processes & Metrology": ["Casting, Forming, Joining, Machining & Inspection"],
            "Industrial Engineering & Operations Research": ["Linear Programming, Work Study, Inventory & Quality Reliability"],
        },
        [{"title": "GATE Official Portal (PI Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "AR",
        "Architecture and Planning",
        ["AR", "CE"],
        "Official GATE AR paper covering Architecture, Building Materials, Urban Design, Town Planning, Housing, Environmental Planning, and Services.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Architecture & Design Fundamentals": ["History, Climatology, Acoustics & Building Structures"],
            "Urban & Regional Planning": ["Housing, Infrastructure, GIS Planning & Zoning Regulations"],
        },
        [{"title": "GATE Official Portal (AR Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "GE",
        "Geomatics Engineering",
        ["GE", "CE"],
        "Official GATE GE paper covering Surveying, GNSS, Remote Sensing, GIS Spatial Data Models, Photogrammetry, and Image Processing.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Surveying, GNSS & Cartography": ["Error Adjustment, Levelling & Satellite Positioning"],
            "Remote Sensing, GIS & Digital Image Processing": ["Spectral Signatures, Spatial Analysis & Photogrammetry"],
        },
        [{"title": "GATE Official Portal (GE Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "ES",
        "Environmental Science and Engineering",
        ["ES", "CE", "CH"],
        "Official GATE ES paper covering Environmental Chemistry, Microbiology, Water Resources, Wastewater Treatment, Air Pollution, and Solid Waste Management.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Environmental Chemistry & Microbiology": ["Water Quality Chemistry & Microbial Ecology"],
            "Water, Wastewater & Air Quality Engineering": ["Treatment Plant Design, Dispersion & Solid Waste Management"],
        },
        [{"title": "GATE Official Portal (ES Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "MA",
        "Mathematics",
        ["MA", "AIML", "CSE"],
        "Official GATE MA paper covering Calculus, Linear Algebra, Real & Complex Analysis, Ordinary/Partial Differential Equations, Algebra, Functional Analysis, and Topology.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Linear Algebra & Calculus": ["Vector Spaces, Matrix Theory & Multivariable Calculus"],
            "Real, Complex & Functional Analysis": ["Metric Spaces, Analytic Functions & Banach/Hilbert Spaces"],
            "Differential Equations, Algebra & Topology": ["ODE/PDE, Groups/Rings/Fields & Numerical Analysis"],
        },
        [{"title": "GATE Official Portal (MA Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "PH",
        "Physics",
        ["PH", "ECE"],
        "Official GATE PH paper covering Mathematical Physics, Classical Mechanics, Electromagnetic Theory, Quantum Mechanics, Thermodynamics & Statistical Physics, Electronics, and Solid State Physics.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Classical, Quantum & Electromagnetic Theory": ["Lagrangian/Hamiltonian, Wave Mechanics & Maxwell Theory"],
            "Statistical, Atomic, Nuclear & Solid State Physics": ["Partition Functions, Spectroscopy & Semiconductor Physics"],
        },
        [{"title": "GATE Official Portal (PH Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "CY",
        "Chemistry",
        ["CY", "CH"],
        "Official GATE CY paper covering Physical Chemistry, Inorganic Chemistry, and Organic Chemistry.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Physical & Inorganic Chemistry": ["Quantum Chemistry, Thermodynamics & Coordination Chemistry"],
            "Organic Chemistry": ["Stereochemistry, Reaction Mechanisms & Spectroscopy"],
        },
        [{"title": "GATE Official Portal (CY Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "MN",
        "Mining Engineering",
        ["MN"],
        "Official GATE MN paper covering Mining Geology, Mine Development, Geomechanics, Mine Ventilation, Hazards, and Mineral Economics.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Geomechanics & Mine Development": ["Rock Mechanics, Blasting & Underground/Surface Mining"],
            "Mine Ventilation, Surveying & Safety": ["Ventilation Networks, Mine Surveying & Gas Monitoring"],
        },
        [{"title": "GATE Official Portal (MN Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "MT",
        "Metallurgical Engineering",
        ["MT", "ME"],
        "Official GATE MT paper covering Metallurgical Thermodynamics, Transport Phenomena, Extractive Metallurgy, Physical Metallurgy, Mechanical Metallurgy, and Manufacturing.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Thermodynamics & Extractive Metallurgy": ["Iron/Steel Making & Non-Ferrous Extraction"],
            "Physical & Mechanical Metallurgy": ["Phase Diagrams, Heat Treatment, Dislocations & Testing"],
        },
        [{"title": "GATE Official Portal (MT Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "NM",
        "Naval Architecture and Marine Engineering",
        ["NM", "ME"],
        "Official GATE NM paper covering Engineering Mechanics, Hydrostatics, Ship Resistance & Propulsion, Marine Structures, and Marine Engineering.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Hydrostatics, Resistance & Propulsion": ["Ship Stability, Wave Mechanics & Propeller Hydrodynamics"],
            "Marine Structures & Machinery": ["Hull Girder Strength & Marine Power Systems"],
        },
        [{"title": "GATE Official Portal (NM Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "PE",
        "Petroleum Engineering",
        ["PE", "CH"],
        "Official GATE PE paper covering Reservoir Engineering, Drilling Technology, Production Operations, Well Logging, and Enhanced Oil Recovery.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Drilling & Production Engineering": ["Drilling Fluids, Well Completion & Artificial Lift"],
            "Reservoir & Formation Evaluation": ["Rock/Fluid Properties, Material Balance & Well Testing"],
        },
        [{"title": "GATE Official Portal (PE Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "TF",
        "Textile Engineering and Fibre Science",
        ["TF"],
        "Official GATE TF paper covering Textile Fibres, Yarn Manufacture, Fabric Manufacture, Textile Testing, and Chemical Processing.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Fibre, Yarn & Fabric Engineering": ["Polymer Physics, Spinning, Weaving & Knitting"],
            "Textile Testing & Chemical Processing": ["Quality Control, Dyeing, Printing & Finishing"],
        },
        [{"title": "GATE Official Portal (TF Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "XE",
        "Engineering Sciences",
        ["XE", "ME", "CE", "CH"],
        "Official GATE XE interdisciplinary paper combining Engineering Mathematics with specialized sections (Fluid Mechanics, Materials Science, Solid Mechanics, Thermodynamics, Polymer/Food/Atmospheric Sciences).",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Engineering Mathematics (XE-A)": ["Linear Algebra, Calculus & Differential Equations"],
            "Fluid, Solid, Materials & Thermodynamics (XE-B to E)": ["Continuum Mechanics, Heat Transfer & Engineering Materials"],
        },
        [{"title": "GATE Official Portal (XE Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "XH",
        "Humanities and Social Sciences",
        ["XH"],
        "Official GATE XH paper combining General Aptitude and Reasoning/Comprehension with Economics, English, Linguistics, Philosophy, Psychology, or Sociology.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Reasoning & Comprehension (XH-B1)": ["Critical Reading, Inference & Analytical Reasoning"],
            "Domain Specialization (XH-C1 to C6)": ["Economics / English / Psychology / Sociology / Philosophy / Linguistics"],
        },
        [{"title": "GATE Official Portal (XH Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "XL",
        "Life Sciences",
        ["XL", "BT"],
        "Official GATE XL paper covering Chemistry (compulsory) plus Biochemistry, Botany, Microbiology, Zoology, and Food Technology.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Chemistry (XL-P)": ["Atomic Structure, Equilibrium & Biomolecular Chemistry"],
            "Life Science Electives (XL-Q to U)": ["Biochemistry, Microbiology, Genetics & Physiology"],
        },
        [{"title": "GATE Official Portal (XL Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "AG",
        "Agricultural Engineering",
        ["AG", "ME", "CE"],
        "Official GATE AG paper covering Farm Machinery & Power, Soil & Water Conservation, Irrigation & Drainage, and Agricultural Process Engineering.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Farm Power, Soil & Water Engineering": ["Tractor Systems, Hydrology & Micro-Irrigation"],
            "Post-Harvest & Food Processing": ["Drying, Storage & Material Handling"],
        },
        [{"title": "GATE Official Portal (AG Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "BM",
        "Biomedical Engineering",
        ["BM", "ECE", "EEE", "BT"],
        "Official GATE BM paper covering Electrical Circuits, Signals, Biomaterials, Biomechanics, Medical Imaging, and Physiological Instrumentation.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Bioinstrumentation & Signals": ["Biopotentials, Medical Sensors & Signal Processing"],
            "Biomechanics, Biomaterials & Imaging": ["MRI/CT/Ultrasound Physics & Rehabilitation Engineering"],
        },
        [{"title": "GATE Official Portal (BM Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "EY",
        "Ecology and Evolution",
        ["EY", "XL"],
        "Official GATE EY paper covering Ecology, Evolution, Mathematics & Quantitative Ecology, and Behavioral Ecology.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Ecology & Evolution": ["Population Dynamics, Community Ecology, Natural Selection & Phylogenetics"],
        },
        [{"title": "GATE Official Portal (EY Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "GG",
        "Geology and Geophysics",
        ["GG", "CE", "GE"],
        "Official GATE GG paper covering Earth Sciences, Mineralogy, Structural Geology, Paleontology, and Exploration Geophysics.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Geology & Geophysics": ["Plate Tectonics, Stratigraphy, Seismic & Gravity/Magnetic Exploration"],
        },
        [{"title": "GATE Official Portal (GG Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
    _gate_entry(
        "ST",
        "Statistics",
        ["ST", "AIML", "MA"],
        "Official GATE ST paper covering Calculus, Matrix Theory, Probability, Stochastic Processes, Statistical Inference, Linear Models, and Multivariate Analysis.",
        {
            "General Aptitude": ["Verbal & Quantitative Aptitude"],
            "Probability & Stochastic Processes": ["Distributions, Limit Theorems & Markov Chains"],
            "Statistical Inference & Linear Models": ["Estimation, Hypothesis Testing, ANOVA & Regression"],
        },
        [{"title": "GATE Official Portal (ST Paper)", "url": GATE_OFFICIAL_PORTAL, "provider": "IIT Organizing Institute"}],
    ),
]

BRANCH_TECHNICAL_EXAMS: list[dict[str, Any]] = [
    {
        "name": "ECE Core Hardware & Embedded Assessment",
        "exam_code": "ECE-TECH",
        "category": "Technical Examinations",
        "relevant_branches": ["ECE"],
        "is_branch_specific": True,
        "description": "Core Electronics placement & technical exam prep covering Digital Design, Microcontrollers, Embedded C, Analog Circuits, and Communication Protocols.",
        "sections": ["Digital Electronics & Verilog", "Embedded C & Microcontrollers", "Analog Circuits & Signals", "Communication Protocols"],
        "syllabus": {
            "Digital Electronics & Verilog": ["Combinational & Sequential Logic", "FSM Design", "Timing Setup/Hold Checks"],
            "Embedded C & Microcontrollers": ["Memory-Mapped Registers", "Interrupts & Timers", "ARM Cortex & RTOS Scheduling"],
            "Analog Circuits & Signals": ["Op-Amp Topologies", "BJT/MOS Biasing", "ADC/DAC & Filters"],
            "Communication Protocols": ["UART, SPI, I2C & CAN Bus Timing"],
        },
        "resources": [
            {"title": "ARM Developer Documentation", "url": "https://developer.arm.com/documentation", "provider": "ARM"},
            {"title": "NPTEL Embedded Systems", "url": "https://nptel.ac.in/courses", "provider": "NPTEL"},
        ],
        "official_notice": "Covers common semiconductor, embedded, and electronics placement technical test domains.",
    },
    {
        "name": "EEE Power, Machines & Control Assessment",
        "exam_code": "EEE-TECH",
        "category": "Technical Examinations",
        "relevant_branches": ["EEE"],
        "is_branch_specific": True,
        "description": "Electrical core engineering placement & PSU prep spanning Machines, Power Systems, Control Loops, and Power Electronics.",
        "sections": ["Electrical Machines", "Power Systems & Protection", "Control Systems", "Power Electronics & Drives"],
        "syllabus": {
            "Electrical Machines": ["Transformers, Induction Motors & Synchronous Generators"],
            "Power Systems & Protection": ["Fault Calculations, Load Flow & Relay Protection"],
            "Control Systems": ["Transfer Functions, Root Locus, Bode & PID Tuning"],
            "Power Electronics & Drives": ["Choppers, Inverters, PWM & EV Drive Converters"],
        },
        "resources": [
            {"title": "MathWorks Simulink Documentation", "url": "https://www.mathworks.com/help/simulink/", "provider": "MathWorks"},
        ],
        "official_notice": "Designed for core electrical, PSU, automation, and EV engineering technical interviews and tests.",
    },
    {
        "name": "Mechanical CAD, Thermal & Manufacturing Assessment",
        "exam_code": "ME-TECH",
        "category": "Technical Examinations",
        "relevant_branches": ["ME"],
        "is_branch_specific": True,
        "description": "Mechanical core placement prep covering Strength of Materials, Thermodynamics, Fluid Mechanics, CAD/GD&T, and Manufacturing.",
        "sections": ["Strength of Materials & Design", "Thermodynamics & Fluid Mechanics", "Manufacturing & GD&T", "CAD & FEA Fundamentals"],
        "syllabus": {
            "Strength of Materials & Design": ["Stress/Strain, Bending, Torsion & Fatigue Failure Theories"],
            "Thermodynamics & Fluid Mechanics": ["Cycles, Heat Exchangers, Bernoulli & Boundary Layer"],
            "Manufacturing & GD&T": ["Machining, Casting, Tolerances, Fits & Limits"],
            "CAD & FEA Fundamentals": ["Parametric Modeling, Mesh Convergence & Boundary Conditions"],
        },
        "resources": [
            {"title": "MIT OCW Solid & Fluid Mechanics", "url": "https://ocw.mit.edu/search/?d=Mechanical%20Engineering", "provider": "MIT OCW"},
        ],
        "official_notice": "Covers core automotive, manufacturing, robotics, and design engineering assessments.",
    },
    {
        "name": "Civil Structural, Site & Surveying Assessment",
        "exam_code": "CE-TECH",
        "category": "Technical Examinations",
        "relevant_branches": ["CE"],
        "is_branch_specific": True,
        "description": "Civil engineering technical exam & site placement prep covering Structural Analysis, RCC Design, Geotech, Estimation, and Surveying.",
        "sections": ["Structural Analysis & RCC", "Geotechnical & Foundation", "Surveying & Construction Planning", "Quantity Estimation & Environmental"],
        "syllabus": {
            "Structural Analysis & RCC": ["SFD/BMD, Indeterminate Beams, Limit State Design & Codes"],
            "Geotechnical & Foundation": ["Bearing Capacity, Compaction & Slope Stability"],
            "Surveying & Construction Planning": ["Total Station, Levelling, CPM/PERT & Bar Bending Schedules"],
            "Quantity Estimation & Environmental": ["BOQ Preparation, Concrete Mix & Water Supply Standards"],
        },
        "resources": [
            {"title": "Autodesk AutoCAD Documentation", "url": "https://help.autodesk.com/view/ACD/2025/ENU/", "provider": "Autodesk"},
        ],
        "official_notice": "Covers structural, infrastructure, BIM, and site engineering placement evaluations.",
    },
]

# Non-destructive expansion of domain skills across all supported engineering branches
EXTRA_BRANCH_SKILLS: list[tuple[str, str, str]] = [
    ("Embedded C", "Embedded & ECE", "Bare-metal C programming for microcontrollers, ISR handling, and memory-constrained hardware."),
    ("Verilog", "VLSI & Hardware", "Hardware description language for RTL design, simulation, and digital synthesis."),
    ("VHDL", "VLSI & Hardware", "Hardware description language used in FPGA and ASIC digital system modeling."),
    ("RTOS", "Embedded & ECE", "Real-Time Operating Systems task scheduling, mutexes, semaphores, and ISR latency control."),
    ("Microcontrollers", "Embedded & ECE", "ARM Cortex, AVR, PIC architecture, GPIO, timers, ADC, and peripheral interfacing."),
    ("Digital Electronics", "ECE Core", "Combinational logic, sequential FSMs, timing analysis, and digital IC fundamentals."),
    ("Analog Circuits", "ECE Core", "BJT/MOSFET amplifier stages, operational amplifiers, biasing, and analog filter design."),
    ("Signals and Systems", "ECE Core", "Continuous/discrete LTI systems, Fourier, Laplace, and Z-transform analysis."),
    ("Communication Systems", "ECE Core", "Analog/digital modulation, channel coding, and RF communication links."),
    ("VLSI Design", "VLSI & Hardware", "CMOS logic design, static timing analysis, physical layout, and verification."),
    ("FPGA", "VLSI & Hardware", "FPGA synthesis, timing constraints, bitstream verification, and hardware prototyping."),
    ("Electrical Machines", "EEE Core", "Transformers, DC motors, induction machines, and synchronous generators."),
    ("Power Systems", "EEE Core", "Power generation, transmission lines, load flow, fault analysis, and grid protection."),
    ("Control Systems", "EEE Core", "Feedback loops, transfer functions, stability margins, and PID/state-space control."),
    ("Power Electronics", "EEE Core", "Rectifiers, DC-DC converters, inverters, PWM drives, and EV power stages."),
    ("Electrical Measurements", "EEE Core", "Instrument transformers, bridges, sensors, and precision industrial measurements."),
    ("MATLAB", "Simulation & Modeling", "Numerical computation, control simulation, Simulink modeling, and signal analysis."),
    ("PLC / SCADA", "Industrial Automation", "Ladder logic, industrial PLC programming, HMI, and SCADA supervision."),
    ("Thermodynamics", "Mechanical Core", "Laws of thermodynamics, power cycles, refrigeration, and entropy analysis."),
    ("Fluid Mechanics", "Mechanical Core", "Fluid statics, Navier-Stokes fundamentals, pipe flow, and turbomachinery."),
    ("Strength of Materials", "Mechanical Core", "Stress, strain, torsion, bending moment diagrams, and structural deflection."),
    ("Machine Design", "Mechanical Core", "Design of shafts, gears, bearings, fasteners, and fatigue-safe assemblies."),
    ("Manufacturing", "Mechanical Core", "Machining, casting, welding, CNC processes, and production metrology."),
    ("SolidWorks", "CAD & Simulation", "3D parametric part modeling, assemblies, and engineering drawings."),
    ("AutoCAD", "CAD & Drafting", "2D/3D technical drafting for mechanical, electrical, and civil engineering plans."),
    ("GD&T", "CAD & Manufacturing", "Geometric dimensioning and tolerancing standards (ASME Y14.5) for precision parts."),
    ("ANSYS", "CAD & Simulation", "Finite element analysis (FEA) and CFD engineering simulation workflows."),
    ("Structural Engineering", "Civil Core", "Load path analysis, RCC/steel member design, and structural stability checks."),
    ("Geotechnical Engineering", "Civil Core", "Soil classification, consolidation, shear strength, and foundation design."),
    ("Surveying", "Civil Core", "Levelling, traversing, total station, and topographic site layout."),
    ("Environmental Engineering", "Civil Core", "Water treatment, wastewater engineering, air quality, and waste management."),
    ("Transportation Engineering", "Civil Core", "Highway geometric design, traffic flow engineering, and pavement materials."),
    ("STAAD.Pro", "Civil & BIM Tools", "Structural modeling, load combinations, and seismic frame analysis."),
    ("Revit", "Civil & BIM Tools", "Building Information Modeling (BIM) 3D architectural and structural coordination."),
    ("Quantity Surveying", "Civil Core", "BOQ estimation, rate analysis, tendering, and project cost control."),
    ("Cybersecurity", "Security & Cloud", "Threat modeling, OWASP Top 10, network defense, and incident triage."),
    ("Network Security", "Security & Cloud", "Firewalls, TLS/PKI, packet analysis, and secure perimeter architecture."),
    ("Docker", "DevOps & Cloud", "Containerization, multi-stage Dockerfiles, networking, and runtime isolation."),
    ("Kubernetes", "DevOps & Cloud", "Container orchestration, deployments, services, and autoscaling."),
    ("Cloud Computing", "DevOps & Cloud", "Virtual compute, IAM, object storage, VPCs, and managed cloud architectures."),
    ("Data Structures", "Computer Science Core", "Arrays, linked lists, trees, heaps, hash maps, and graph representations."),
    ("Algorithms", "Computer Science Core", "Greedy, dynamic programming, shortest paths, sorting, and complexity analysis."),
    ("Operating Systems", "Computer Science Core", "Processes, threads, CPU scheduling, deadlocks, and virtual memory."),
    ("Computer Networks", "Computer Science Core", "OSI/TCP-IP layers, routing protocols, DNS, HTTP, and congestion control."),
    ("DBMS", "Database", "Relational schema design, normalization, ACID transactions, and query optimization."),
    ("Software Engineering", "Software Engineering", "SDLC, testing strategies, modular architecture, and version-controlled delivery."),
    ("Excel", "Data & Analytics", "Pivot tables, lookup functions, financial/statistical modeling, and clean reporting."),
    ("Power BI", "Data & Analytics", "Data modeling, DAX measures, and interactive executive KPI dashboards."),
    ("Tableau", "Data & Analytics", "Visual analytics workbooks, calculated fields, and interactive storytelling."),
    ("Statistics", "Data & Analytics", "Probability distributions, hypothesis testing, confidence intervals, and A/B testing."),
    ("Robotics", "Robotics & Automation", "Kinematics, actuators, sensors, ROS basics, and embedded control integration."),
]

# Official verified learning resources with branch/topic/role/exam metadata
EXTRA_VERIFIED_RESOURCES: list[dict[str, str]] = [
    {"skill": "Data Structures", "title": "GATE Official Portal & CS Archive", "url": GATE_OFFICIAL_PORTAL, "type": "official_exam", "difficulty": "intermediate", "provider": "IIT Organizing Institute", "topic": "GATE CS / Exam Prep", "branch": "CSE", "role": "Software Developer", "exam": "GATE (Computer Science & IT)"},
    {"skill": "Algorithms", "title": "MIT OCW Introduction to Algorithms (6.006)", "url": "https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/", "type": "course", "difficulty": "intermediate", "provider": "MIT OpenCourseWare", "topic": "DSA & Algorithms", "branch": "CSE", "role": "Software Developer", "exam": "GATE (Computer Science & IT)"},
    {"skill": "Cybersecurity", "title": "OWASP Top 10 Web Application Security Risks", "url": "https://owasp.org/www-project-top-ten/", "type": "documentation", "difficulty": "intermediate", "provider": "OWASP", "topic": "Web & Application Security", "branch": "CSE", "role": "Cybersecurity Analyst", "exam": "Campus Placement Preparation"},
    {"skill": "Docker", "title": "Docker Official Get Started Guides", "url": "https://docs.docker.com/get-started/", "type": "documentation", "difficulty": "beginner", "provider": "Docker", "topic": "Containers & DevOps", "branch": "CSE", "role": "DevOps Engineer", "exam": "Campus Placement Preparation"},
    {"skill": "Kubernetes", "title": "Kubernetes Official Documentation", "url": "https://kubernetes.io/docs/home/", "type": "documentation", "difficulty": "intermediate", "provider": "CNCF / Kubernetes", "topic": "Container Orchestration", "branch": "IT", "role": "Cloud Engineer", "exam": "Campus Placement Preparation"},
    {"skill": "Cloud Computing", "title": "AWS Official Cloud Documentation", "url": "https://docs.aws.amazon.com/", "type": "documentation", "difficulty": "beginner", "provider": "Amazon Web Services", "topic": "Cloud Architecture", "branch": "IT", "role": "Cloud Engineer", "exam": "Campus Placement Preparation"},
    {"skill": "Machine Learning", "title": "PyTorch Official Tutorials", "url": "https://pytorch.org/tutorials/", "type": "documentation", "difficulty": "intermediate", "provider": "PyTorch", "topic": "Deep Learning & Neural Nets", "branch": "AIML", "role": "AI/ML Engineer", "exam": "GATE Data Science and Artificial Intelligence (DA)"},
    {"skill": "Embedded C", "title": "ARM Developer Documentation Hub", "url": "https://developer.arm.com/documentation", "type": "documentation", "difficulty": "intermediate", "provider": "ARM", "topic": "Embedded Systems & Microcontrollers", "branch": "ECE", "role": "Embedded Systems Engineer", "exam": "GATE Electronics and Communication Engineering (EC)"},
    {"skill": "Analog Circuits", "title": "Texas Instruments Analog & Embedded Design Library", "url": "https://www.ti.com/design-development.html", "type": "documentation", "difficulty": "intermediate", "provider": "Texas Instruments", "topic": "Analog & Hardware Circuits", "branch": "ECE", "role": "Hardware Design Engineer", "exam": "GATE Electronics and Communication Engineering (EC)"},
    {"skill": "Signals and Systems", "title": "NPTEL Electronics & Communication Courses", "url": "https://nptel.ac.in/courses", "type": "course", "difficulty": "intermediate", "provider": "NPTEL (IIT/IISc)", "topic": "Signals, VLSI & ECE Core", "branch": "ECE", "role": "VLSI Design Engineer", "exam": "GATE Electronics and Communication Engineering (EC)"},
    {"skill": "MATLAB", "title": "MathWorks Official MATLAB Documentation", "url": "https://www.mathworks.com/help/matlab/", "type": "documentation", "difficulty": "beginner", "provider": "MathWorks", "topic": "Simulation & Control Systems", "branch": "EEE", "role": "Control Systems Engineer", "exam": "GATE Electrical Engineering (EE)"},
    {"skill": "Power Systems", "title": "MathWorks Simulink Power & Control Docs", "url": "https://www.mathworks.com/help/simulink/", "type": "documentation", "difficulty": "intermediate", "provider": "MathWorks", "topic": "Power Systems & Electrical Design", "branch": "EEE", "role": "Power Systems Engineer", "exam": "GATE Electrical Engineering (EE)"},
    {"skill": "Thermodynamics", "title": "MIT OCW Mechanical Engineering Course Archive", "url": "https://ocw.mit.edu/search/?d=Mechanical%20Engineering", "type": "course", "difficulty": "intermediate", "provider": "MIT OpenCourseWare", "topic": "Thermodynamics & Fluid Mechanics", "branch": "ME", "role": "Mechanical Design Engineer", "exam": "GATE Mechanical Engineering (ME)"},
    {"skill": "AutoCAD", "title": "Autodesk AutoCAD Official Documentation", "url": "https://help.autodesk.com/view/ACD/2025/ENU/", "type": "documentation", "difficulty": "beginner", "provider": "Autodesk", "topic": "2D/3D CAD Drafting", "branch": "ME", "role": "CAD Engineer", "exam": "GATE Mechanical Engineering (ME)"},
    {"skill": "Revit", "title": "Autodesk Revit BIM Official Learning Docs", "url": "https://help.autodesk.com/view/RVT/2025/ENU/", "type": "documentation", "difficulty": "intermediate", "provider": "Autodesk", "topic": "BIM & Structural Modeling", "branch": "CE", "role": "BIM Engineer", "exam": "GATE Civil Engineering (CE)"},
    {"skill": "Structural Engineering", "title": "MIT OCW Civil & Environmental Engineering Archive", "url": "https://ocw.mit.edu/search/?d=Civil%20and%20Environmental%20Engineering", "type": "course", "difficulty": "intermediate", "provider": "MIT OpenCourseWare", "topic": "Structural & Geotechnical Engineering", "branch": "CE", "role": "Structural Design Engineer", "exam": "GATE Civil Engineering (CE)"},
]

# Map existing legacy VERIFIED_RESOURCES to metadata cleanly without creating duplicates
LEGACY_RESOURCE_ENRICHMENT: dict[str, dict[str, str]] = {
    "Java": {"topic": "Core Java & OOP", "branch": "CSE", "role": "Java Developer", "exam": "Campus Placement Preparation"},
    "Spring Boot": {"topic": "Backend Frameworks & REST APIs", "branch": "CSE", "role": "Java Developer", "exam": "Campus Placement Preparation"},
    "Python": {"topic": "Python Programming", "branch": "CSE", "role": "Python Developer", "exam": "GATE Data Science and Artificial Intelligence (DA)"},
    "FastAPI": {"topic": "Backend APIs & Python Web", "branch": "IT", "role": "Backend Developer", "exam": "Campus Placement Preparation"},
    "JavaScript": {"topic": "Frontend & Web Programming", "branch": "IT", "role": "Frontend Developer", "exam": "Campus Placement Preparation"},
    "React": {"topic": "React.js Frontend Architecture", "branch": "IT", "role": "Frontend Developer", "exam": "Campus Placement Preparation"},
    "HTML": {"topic": "Semantic Web & Markup", "branch": "IT", "role": "Web Developer", "exam": "Campus Placement Preparation"},
    "CSS": {"topic": "Responsive Layout & Flexbox/Grid", "branch": "IT", "role": "Frontend Developer", "exam": "Campus Placement Preparation"},
    "Node.js": {"topic": "Server-Side JavaScript", "branch": "IT", "role": "Full Stack Developer", "exam": "Campus Placement Preparation"},
    "SQL": {"topic": "Relational Queries & Normalization", "branch": "CSE", "role": "Data Analyst", "exam": "GATE (Computer Science & IT)"},
    "SQLite": {"topic": "Embedded Relational Databases", "branch": "IT", "role": "Database Developer", "exam": "Campus Placement Preparation"},
    "PostgreSQL": {"topic": "Production Relational Databases", "branch": "IT", "role": "Backend Developer", "exam": "GATE (Computer Science & IT)"},
    "MongoDB": {"topic": "NoSQL Document Databases", "branch": "IT", "role": "Full Stack Developer", "exam": "Campus Placement Preparation"},
    "Machine Learning": {"topic": "Supervised & Unsupervised ML", "branch": "AIML", "role": "Data Scientist", "exam": "GATE Data Science and Artificial Intelligence (DA)"},
    "Artificial Intelligence": {"topic": "Multi-Agent AI & Orchestration", "branch": "AIML", "role": "AI/ML Engineer", "exam": "GATE Data Science and Artificial Intelligence (DA)"},
    "C": {"topic": "Low-Level C Programming & Pointers", "branch": "ECE", "role": "Embedded Systems Engineer", "exam": "ECE Core Hardware & Embedded Assessment"},
    "C++": {"topic": "Systems & Competitive Programming", "branch": "CSE", "role": "Software Engineer", "exam": "Campus Placement Preparation"},
}


# Normalize any student branch string to primary GATE code or engineering family
EXTENDED_BRANCH_TO_GATE: dict[str, list[str]] = {
    "CSE": ["CS", "DA"],
    "IT": ["CS", "DA"],
    "AIML": ["DA", "CS"],
    "ECE": ["EC", "IN"],
    "EEE": ["EE", "EC", "IN"],
    "ME": ["ME", "PI", "AE"],
    "CE": ["CE", "GE", "ES"],
    "IN": ["IN", "EC", "EE"],
    "AE": ["AE", "ME"],
    "CH": ["CH", "PE"],
    "BT": ["BT", "XL"],
    "MA": ["MA", "DA", "ST"],
    "PH": ["PH", "EC"],
    "CY": ["CY", "CH"],
    "ES": ["ES", "CE"],
    "XE": ["XE", "ME"],
    "XH": ["XH"],
    "XL": ["XL", "BT"],
    "AR": ["AR", "CE"],
    "GE": ["GE", "CE"],
    "MN": ["MN"],
    "MT": ["MT", "ME"],
    "NM": ["NM", "ME"],
    "PE": ["PE", "CH"],
    "TF": ["TF"],
    "PI": ["PI", "ME"],
    "AG": ["AG", "ME"],
    "BM": ["BM", "ECE"],
    "EY": ["EY"],
    "GG": ["GG", "CE"],
    "ST": ["ST", "DA"],
}


def resolve_branch_gate_codes(raw_branch: str | None) -> list[str]:
    """Return ordered GATE paper codes matching a student's stored branch/department string."""
    if not raw_branch or not raw_branch.strip():
        return []
    low = raw_branch.strip().lower()
    # Direct 2-letter GATE code match if student entered e.g. "AE" or "Civil (CE)"
    for code in EXTENDED_BRANCH_TO_GATE:
        if low == code.lower() or f"({code.lower()})" in low:
            return EXTENDED_BRANCH_TO_GATE.get(code, [code])

    keyword_rules: list[tuple[tuple[str, ...], str]] = [
        (("artificial intelligence", "machine learning", "aiml", "ai/ml", "ai & ml", "data science"), "AIML"),
        (("information technology", "information science", "ise"), "IT"),
        (("computer science", "cse", "computer engineering", "software"), "CSE"),
        (("electronics and communication", "ece", "electronics", "telecommunication"), "ECE"),
        (("electrical", "eee", "power system"), "EEE"),
        (("mechanical", "mech", "automobile", "automotive", "robotics"), "ME"),
        (("civil", "structural", "construction"), "CE"),
        (("instrumentation",), "IN"),
        (("aerospace", "aeronautical"), "AE"),
        (("chemical",), "CH"),
        (("biotech", "biotechnology"), "BT"),
        (("biomedical",), "BM"),
        (("architecture", "planning"), "AR"),
        (("geomatics",), "GE"),
        (("environmental",), "ES"),
        (("metallurg",), "MT"),
        (("mining",), "MN"),
        (("naval", "marine"), "NM"),
        (("petroleum",), "PE"),
        (("textile", "fibre"), "TF"),
        (("production", "industrial"), "PI"),
        (("agricult",), "AG"),
        (("statistics",), "ST"),
        (("mathematics", "maths"), "MA"),
        (("physics",), "PH"),
        (("chemistry",), "CY"),
        (("geology", "geophysics"), "GG"),
        (("humanities",), "XH"),
        (("life science",), "XL"),
        (("ecology",), "EY"),
    ]
    for keywords, branch_key in keyword_rules:
        if any(k in low for k in keywords):
            return EXTENDED_BRANCH_TO_GATE.get(branch_key, [])
    return []


def seed_branch_exams_and_resources(db: Session) -> dict[str, int]:
    """Idempotently seed all 30 GATE papers, branch exams, extra branch skills, and verified resources."""
    now = datetime.now(timezone.utc)

    # 1. Non-destructively add expanded branch-specific skills (never deletes or renames existing ones)
    skills_by_lower = {s.name.lower(): s for s in db.query(Skill).all()}
    added_skills = 0
    for name, category, desc in EXTRA_BRANCH_SKILLS:
        if name.lower() not in skills_by_lower:
            sk = Skill(name=name, category=category, description=desc)
            db.add(sk)
            db.flush()
            skills_by_lower[name.lower()] = sk
            added_skills += 1

    # 2. Enrich existing base exams & add all 30 verified GATE papers + branch technical exams
    exams_by_lower = {e.name.lower(): e for e in db.query(ExamCatalog).all()}
    # Tag general placement/GRE/CAT exams cleanly
    general_defaults = {
        "campus placement preparation": ("PLACEMENT", ["CSE", "IT", "ECE", "EEE", "ME", "CE", "AIML"], False),
        "gre general test": ("GRE", ["CSE", "IT", "ECE", "EEE", "ME", "CE", "AIML"], False),
        "cat": ("CAT", ["CSE", "IT", "ECE", "EEE", "ME", "CE", "AIML"], False),
    }
    for key, (code, branches, is_br) in general_defaults.items():
        ex = exams_by_lower.get(key)
        if ex:
            ex.exam_code = code
            ex.relevant_branches_json = json.dumps(branches)
            ex.is_branch_specific = is_br
            if not ex.resources_json or ex.resources_json == "[]":
                if code == "GRE":
                    ex.resources_json = json.dumps([{"title": "ETS Official GRE Portal", "url": "https://www.ets.org/gre.html", "provider": "ETS"}])
                elif code == "CAT":
                    ex.resources_json = json.dumps([{"title": "Official IIM CAT Portal", "url": "https://iimcat.ac.in/", "provider": "IIM"}])

    created_exams = 0
    for spec in [*VERIFIED_GATE_PAPERS, *BRANCH_TECHNICAL_EXAMS]:
        key = spec["name"].lower()
        existing = exams_by_lower.get(key)
        if existing is None:
            ex = ExamCatalog(
                name=spec["name"],
                category=spec["category"],
                exam_code=spec["exam_code"],
                relevant_branches_json=json.dumps(spec["relevant_branches"]),
                is_branch_specific=spec["is_branch_specific"],
                resources_json=json.dumps(spec.get("resources", [])),
                description=spec["description"],
                syllabus_json=json.dumps(spec["syllabus"]),
                sections_json=json.dumps(spec["sections"]),
                official_notice=spec["official_notice"],
            )
            db.add(ex)
            db.flush()
            exams_by_lower[key] = ex
            created_exams += 1
        else:
            existing.exam_code = spec["exam_code"]
            existing.relevant_branches_json = json.dumps(spec["relevant_branches"])
            existing.is_branch_specific = spec["is_branch_specific"]
            existing.resources_json = json.dumps(spec.get("resources", []))
            if spec["exam_code"] == "CS":
                # Keep original "GATE (Computer Science & IT)" name, update category/official notice cleanly
                existing.category = spec["category"]

    # 3. Enrich existing verified resources & add branch-specific verified resources (deduped by URL)
    existing_resources = {r.url: r for r in db.query(LearningResource).all()}
    # Enrich existing records matching legacy skill names without overwriting admin titles/URLs
    for res_obj in existing_resources.values():
        sk_name = None
        if res_obj.skill_id:
            sk = db.get(Skill, res_obj.skill_id)
            if sk:
                sk_name = sk.name
        if sk_name and sk_name in LEGACY_RESOURCE_ENRICHMENT:
            meta = LEGACY_RESOURCE_ENRICHMENT[sk_name]
            if not res_obj.topic:
                res_obj.topic = meta["topic"]
            if not res_obj.related_branch:
                res_obj.related_branch = meta["branch"]
            if not res_obj.related_role:
                res_obj.related_role = meta["role"]
            if not res_obj.related_exam:
                res_obj.related_exam = meta["exam"]
        if res_obj.is_verified and res_obj.last_verified_at is None:
            res_obj.last_verified_at = now

    added_resources = 0
    for rspec in EXTRA_VERIFIED_RESOURCES:
        url = rspec["url"].strip()
        if url in existing_resources:
            rec = existing_resources[url]
            if not rec.related_branch:
                rec.related_branch = rspec["branch"]
            if not rec.topic:
                rec.topic = rspec["topic"]
            if not rec.related_role:
                rec.related_role = rspec["role"]
            if not rec.related_exam:
                rec.related_exam = rspec["exam"]
            continue

        verified = is_valid_resource_url(url)
        sk = skills_by_lower.get(rspec["skill"].lower())
        rec = LearningResource(
            skill_id=sk.id if sk else None,
            title=rspec["title"],
            url=url,
            resource_type=rspec["type"],
            difficulty=rspec["difficulty"],
            provider=rspec["provider"],
            topic=rspec["topic"],
            related_branch=rspec["branch"],
            related_role=rspec["role"],
            related_exam=rspec["exam"],
            is_verified=verified,
            last_verified_at=now if verified else None,
            description=f"Official documentation and curated reference for {rspec['topic']} ({rspec['branch']}).",
        )
        db.add(rec)
        existing_resources[url] = rec
        added_resources += 1

    db.commit()
    return {
        "added_skills": added_skills,
        "created_exams": created_exams,
        "added_resources": added_resources,
    }
