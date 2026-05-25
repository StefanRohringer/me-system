"""
ME Core Class — A single divine formula module
===============================================

Each ME is an autonomous, deterministic information package with:
  - Defined domain and aspect (position in the number system)
  - Formula (configuration/logic)
  - State (current status)
  - Input/Output (defined interface)

No ML, no training, no probabilities.
Pure structure — as described in the texts.
"""

import sqlite3
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from datetime import datetime
from typing import Any, Optional

from me_constants import (
    DOMAIN_COUNT, ASPECTS_PER_DOMAIN, TOTAL_ME,
    CORE_ME, CROSS_ME,
    DOMAINS, ASPECTS, MASTER_NUMBERS,
)

# ─── Database ───────────────────────────────────────────────────────────────
ME_PROJECT_PATH = None  # Resolved dynamically via me_config.get_db_path()


def get_db() -> sqlite3.Connection:
    """Database connection with WAL mode — path resolved dynamically from project config."""
    from me_config import get_db_path
    path = str(get_db_path())
    db = sqlite3.connect(path)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    db.row_factory = sqlite3.Row
    return db


def init_db():
    """Create database schema."""
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS me_module (
            id INTEGER PRIMARY KEY,
            nummer INTEGER NOT NULL UNIQUE,
            domain TEXT NOT NULL,
            aspect_id INTEGER NOT NULL,
            aspect_name TEXT NOT NULL,
            name TEXT NOT NULL,
            formula TEXT DEFAULT '{}',
            state TEXT DEFAULT '{}',
            status TEXT DEFAULT 'initial',
            known INTEGER DEFAULT 1,
            source TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS me_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            me_nummer INTEGER NOT NULL,
            cycle_step INTEGER NOT NULL DEFAULT 0,
            action TEXT NOT NULL,
            input TEXT DEFAULT '',
            output TEXT DEFAULT '',
            error TEXT DEFAULT '',
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS me_cycle (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            step INTEGER NOT NULL,
            active_me TEXT DEFAULT '[]',
            results TEXT DEFAULT '',
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS me_knowledge_gaps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            domain TEXT,
            relevance INTEGER DEFAULT 5,
            status TEXT DEFAULT 'open',
            found_in TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_me_domain ON me_module(domain);
        CREATE INDEX IF NOT EXISTS idx_me_aspect ON me_module(aspect_name);
        CREATE INDEX IF NOT EXISTS idx_me_status ON me_module(status);
        CREATE INDEX IF NOT EXISTS idx_me_known ON me_module(known);
        CREATE INDEX IF NOT EXISTS idx_log_me ON me_log(me_nummer);
        CREATE INDEX IF NOT EXISTS idx_log_cycle ON me_log(cycle_step);
    """)
    db.commit()
    db.close()


# ─── ME Data Class ──────────────────────────────────────────────────────────
@dataclass
class ME:
    """A deterministic formula module in the ME system."""
    nummer: int
    domain: str
    aspect_id: int
    aspect_name: str
    name: str
    formula: dict = field(default_factory=dict)
    state: dict = field(default_factory=dict)
    status: str = "initial"
    known: bool = True
    source: str = ""

    def __post_init__(self):
        # Validate numbers
        if not 1 <= self.nummer <= TOTAL_ME:
            raise ValueError(f"ME number {self.nummer} outside 1-{TOTAL_ME}")
        if self.domain not in DOMAINS and self.nummer > CORE_ME:
            pass  # Cross-section MEs have free domain assignment
        if not 1 <= self.aspect_id <= ASPECTS_PER_DOMAIN:
            raise ValueError(f"Aspect ID {self.aspect_id} outside 1-7")

    @property
    def id_str(self) -> str:
        """ME_XX formatted ID."""
        return f"ME_{self.nummer:02d}"

    @property
    def is_cross_section(self) -> bool:
        return self.nummer > CORE_ME

    def save(self):
        """Persist to database."""
        db = get_db()
        db.execute("""
            INSERT OR REPLACE INTO me_module
            (nummer, domain, aspect_id, aspect_name, name, formula, state,
             status, known, source, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (
            self.nummer, self.domain, self.aspect_id, self.aspect_name,
            self.name, json.dumps(self.formula, ensure_ascii=False),
            json.dumps(self.state, ensure_ascii=False),
            self.status, int(self.known), self.source
        ))
        db.commit()
        db.close()

    def process(self, input_data: dict) -> dict:
        """
        Deterministic transformation.
        No ML. No training. Pure formula application.

        The fate paradox: The formula is fixed (structure),
        but the input is freely chosen (decision).
        """
        self.state["last_input"] = input_data
        self.state["last_processed"] = datetime.now().isoformat()

        try:
            output_data = self._apply_formula(input_data)
            self.status = "active"
            return output_data
        except Exception as e:
            self.status = "error"
            self.state["last_error"] = str(e)
            return {"error": str(e), "me": self.id_str}

    def _apply_formula(self, input_data: dict) -> dict:
        """
        Overridable formula method.
        Default: Transform input through formula rules.

        Each ME overrides this method with its specific logic.
        """
        # Default implementation: enrich input with formula parameters
        output_data = dict(input_data)
        for key, rule in self.formula.items():
            if key in input_data:
                output_data[key] = self._apply_rule(input_data[key], rule)
        return {
            "me": self.id_str,
            "domain": self.domain,
            "aspect": self.aspect_name,
            "input": input_data,
            "output": output_data,
            "formula_name": self.name,
        }

    def _apply_rule(self, value: Any, rule: Any) -> Any:
        """Apply a single rule to a value."""
        if callable(rule):
            return rule(value)
        if isinstance(rule, dict):
            typ = rule.get("type", "equal")
            if typ == "threshold":
                return value > rule.get("min", 0)
            elif typ == "range":
                return rule.get("min", 0) <= value <= rule.get("max", 100)
            elif typ == "transform":
                factor = rule.get("factor", 1)
                return value * factor
            elif typ == "filter":
                allowed = rule.get("values", [])
                return value in allowed
        return value == rule if not callable(rule) else value

    _log_db: sqlite3.Connection = None  # Reusable connection for batch logging

    def log(self, action: str, input_data: str = "", output_data: str = "",
            cycle_step: int = 0, error: str = ""):
        """Log an action. Reuses DB connection within a cycle."""
        if ME._log_db is None:
            ME._log_db = get_db()
        ME._log_db.execute("""
            INSERT INTO me_log (me_nummer, cycle_step, action, input,
                                output, error)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (self.nummer, cycle_step, action, input_data, output_data, error))

    @staticmethod
    def flush_log():
        """Commit and close the cached log connection."""
        if ME._log_db is not None:
            ME._log_db.commit()
            ME._log_db.close()
            ME._log_db = None


# ─── ME Factory ──────────────────────────────────────────────────────────────
def create_me(nummer: int, domain: str = None, aspect_id: int = None) -> ME:
    """
    Create an ME from its number.

    Core MEs (1-84): Domain and aspect derived from position in the 12×7 grid.
    Cross-section MEs (85-94): Metasystem modules.
    """
    if nummer <= CORE_ME:
        # Position in the 12×7 grid
        dom_idx = (nummer - 1) // ASPECTS_PER_DOMAIN  # 0-11
        asp_idx = (nummer - 1) % ASPECTS_PER_DOMAIN   # 0-6
        domain = domain or DOMAINS[dom_idx]
        aspect_id = aspect_id or (asp_idx + 1)
    else:
        domain = domain or "metasystem"
        aspect_id = aspect_id or ((nummer - CORE_ME - 1) % 7 + 1)

    aspect = ASPECTS.get(aspect_id, ASPECTS[1])

    return ME(
        nummer=nummer,
        domain=domain,
        aspect_id=aspect_id,
        aspect_name=aspect["name"],
        name=f"{domain}.{aspect['name']}",
    )


def create_all_me():
    """Initialize all 94 MEs and save to DB (efficient, single commit)."""
    me_list = []
    db = get_db()
    for i in range(1, TOTAL_ME + 1):
        me = create_me(i)
        me_list.append(me)
        db.execute("""
            INSERT OR REPLACE INTO me_module
            (nummer, domain, aspect_id, aspect_name, name, formula, state,
             status, known, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            me.nummer, me.domain, me.aspect_id, me.aspect_name,
            me.name, '{}', '{}',
            'initial', 1, ''
        ))
    db.commit()
    db.close()
    return me_list


def me_from_db(nummer: int) -> Optional[ME]:
    """Load ME from the database."""
    db = get_db()
    row = db.execute(
        "SELECT * FROM me_module WHERE nummer = ?", (nummer,)
    ).fetchone()
    db.close()

    if row is None:
        return None

    return ME(
        nummer=row["nummer"],
        domain=row["domain"],
        aspect_id=row["aspect_id"],
        aspect_name=row["aspect_name"],
        name=row["name"],
        formula=json.loads(row["formula"]) if row["formula"] else {},
        state=json.loads(row["state"]) if row["state"] else {},
        status=row["status"],
        known=bool(row["known"]),
        source=row["source"] or "",
    )


# ─── Initialization ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    all_me = create_all_me()
    print(f"ME System initialized: {len(all_me)} modules")
    print(f"Core MEs: {CORE_ME}")
    print(f"Cross-section MEs: {CROSS_ME}")
    print(f"Total: {TOTAL_ME}")
    print(f"\nNumber framework:")
    for z, b in MASTER_NUMBERS.items():
        print(f"  {z:,} — {b}")
