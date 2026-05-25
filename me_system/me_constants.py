"""
ME-SYSTEM — Domain Configuration
==================================
Generic framework. 12 freely selectable domains.
Define your own knowledge domains per project.

Structure: 12 domains × 7 aspects + 10 cross-sectional ME = 94 ME
"""
from pathlib import Path

# ─── Number framework ──────────────────────────────────────────────────
DOMAIN_COUNT = 12
ASPECTS_PER_DOMAIN = 7
CORE_ME = DOMAIN_COUNT * ASPECTS_PER_DOMAIN   # 84
CROSS_ME = 10
TOTAL_ME = CORE_ME + CROSS_ME                   # 94
CYCLE_STEPS = 72
FULL_CIRCLE = 360

# ─── Domains (adjust per project) ─────────────────────────────────────
# Replace these placeholders with your 12 knowledge domains.
# Example technology: material, manufacturing, quality, maintenance, ...
# Example medicine: diagnosis, symptoms, medication, surgery, ...
DOMAINS = [
    "domain_01",   # 1  — Freely definable
    "domain_02",   # 2
    "domain_03",   # 3
    "domain_04",   # 4
    "domain_05",   # 5
    "domain_06",   # 6
    "domain_07",   # 7
    "domain_08",   # 8
    "domain_09",   # 9
    "domain_10",   # 10
    "domain_11",   # 11
    "domain_12",   # 12
]

# ─── The 7 aspects (immutable) ──────────────────────────────────────────
# Each domain runs through this cycle:
# Observe → Understand → Formulate → Decide → Act → Check → Learn
ASPECTS = {
    1: {
        "name": "observe",
        "function": "Perceive, scan, check inputs",
        "description": "What is? What comes in? What signals are present?",
    },
    2: {
        "name": "understand",
        "function": "Analyze, recognize patterns, classify",
        "description": "What does it mean? What patterns emerge? What context?",
    },
    3: {
        "name": "formulate",
        "function": "Apply rules, transform, compute",
        "description": "Which formula applies? How is transformation done?",
    },
    4: {
        "name": "decide",
        "function": "Judge, choose, prioritize",
        "description": "What needs to be done? In what order?",
    },
    5: {
        "name": "act",
        "function": "Execute, write, send, move",
        "description": "Execute action. Produce result.",
    },
    6: {
        "name": "check",
        "function": "Validate, test, ensure quality",
        "description": "Was the action correct? Does the result match?",
    },
    7: {
        "name": "learn",
        "function": "Save, update, grow knowledge",
        "description": "What have we learned? Which formula needs adjustment?",
    },
}

# ─── Master numbers ────────────────────────────────────────────────────
MASTER_NUMBERS = {
    12: "Knowledge domains (freely selectable per project)",
    7: "Aspects (Observe → Understand → Formulate → Decide → Act → Check → Learn)",
    72: "Cycle steps (project-dependent; default value)",
    94: "ME formulas (84 core + 10 cross-sectional ME)",
    360: "Full circle of process knowledge",
}
