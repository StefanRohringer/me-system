#!/usr/bin/env python3
"""
ME-SYSTEM — Autonomous Formula Refiner
========================================
Phase 2: Refines ALL 94 ME formulas with specific
parameters from the source texts. Fully autonomous.

Extracts per ME:
  - Key terms from the text context
  - Value ranges and thresholds
  - Relationships to other ME
  - Concrete rules from the sources

No LLM. Pure text extraction + structuring.
"""

import sys, json, re, time, signal
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Optional

# ─── Project Configuration ────────────────────────────────────────────
from me_config import get_project_dir, get_text_sources, get_log_file, add_to_syspath
add_to_syspath()
TEXT_DIR = get_text_sources()
LOG = get_log_file("refiner_log.txt")

from me_core import init_db, get_db, TOTAL_ME
from me_constants import DOMAINS, ASPECTS

# ─── Domain-Specific Extraction Patterns ─────────────────────────────────
# Configure per project: map domain names to file patterns and regex rules.
# Example:
# DOMAIN_PATTERNS = {
#     "my_domain": {
#         "files": ["source_text.txt"],
#         "patterns": {"key": r"regex_pattern"},
#     },
# }
DOMAIN_PATTERNS = {}


class FormulaRefiner:
    """Extracts specific parameters for each ME formula from the texts."""

    def __init__(self):
        init_db()
        self.db = get_db()
        self.running = True
        signal.signal(signal.SIGINT, self._stop)
        signal.signal(signal.SIGTERM, self._stop)

    def _stop(self, *args):
        self.running = False
        print("Refiner stopping (next iteration break)...", flush=True)

    def _log(self, msg: str):
        now = datetime.now().strftime("%H:%M:%S")
        line = f"[{now}] {msg}"
        print(line, flush=True)
        with open(LOG, "a") as f:
            f.write(line + "\n")

    def _read_text(self, file_name: str) -> str:
        path = TEXT_DIR / file_name
        if path.exists():
            return path.read_text(errors='ignore')
        return ""

    def _extract_parameters(self, domain: str, aspect: str) -> dict:
        """Extract domain-specific parameters from source texts."""
        dom_cfg = DOMAIN_PATTERNS.get(domain)
        if not dom_cfg:
            return {}

        params = {}
        all_finds = []

        for file_name in dom_cfg.get("files", [])[:3]:
            text = self._read_text(file_name)
            if not text:
                continue

            for param_name, pattern in dom_cfg.get("patterns", {}).items():
                matches = re.findall(pattern, text, re.IGNORECASE)
                if matches:
                    # Count top values
                    counter = Counter(m.lower() for m in matches)
                    top = [w for w, _ in counter.most_common(8)]
                    params[param_name] = top
                    all_finds.extend(matches[:50])

        # Additional: aspect-specific refinement
        aspect_patterns = {
            "observe": r"(?:observe|see|watch|perceive|vision|eye|appear)\w*",
            "understand": r"(?:understand|know|recognize|wisdom|insight|pattern)\w*",
            "formulate": r"(?:formula|rule|law|code|recipe|pattern|template)\w*",
            "decide": r"(?:decide|choose|judge|determine|fate|select|priority)\w*",
            "act": r"(?:act|do|make|create|build|form|execute|work)\w*",
            "check": r"(?:check|test|measure|verify|validate|quality|proof)\w*",
            "learn": r"(?:learn|teach|knowledge|experience|memory|master)\w*",
        }
        if aspect in aspect_patterns:
            for file_name in dom_cfg.get("files", [])[:2]:
                text = self._read_text(file_name)
                if text:
                    m = re.findall(aspect_patterns[aspect], text, re.IGNORECASE)
                    if m:
                        c = Counter(w.lower() for w in m)
                        params["aspect_specific"] = [w for w, _ in c.most_common(5)]

        params["sources"] = [d for d in dom_cfg.get("files", [])[:3]]
        params["find_count"] = len(all_finds)
        params["refined_at"] = datetime.now().isoformat()

        return params

    def _refine_me(self, nummer: int) -> bool:
        """Enrich a single ME with specific parameters."""
        row = self.db.execute(
            "SELECT * FROM me_module WHERE nummer=?", (nummer,)
        ).fetchone()
        if not row:
            return False

        domain = row["domain"]
        aspect = row["aspect_name"]
        params = self._extract_parameters(domain, aspect)

        if not params or params.get("find_count", 0) < 2:
            return False

        # Read old formula, merge with new parameters
        old_formula = json.loads(row["formula"]) if row["formula"] else {}
        old_formula.update({
            "parameter": params,
            "domain_type": domain,
            "aspect_function": ASPECTS.get(row["aspect_id"], {}).get("function", ""),
            "refined": True,
        })

        self.db.execute("""
            UPDATE me_module SET
                formula=?, status='refined', updated_at=CURRENT_TIMESTAMP
            WHERE nummer=?
        """, (json.dumps(old_formula, ensure_ascii=False), nummer))
        self.db.commit()

        return True

    def refine_all(self):
        """Refine ALL 94 ME — fully autonomous."""
        self._log("═══ FORMULA REFINER STARTED ═══")

        refined = 0
        for nummer in range(1, TOTAL_ME + 1):
            if not self.running:
                break

            row = self.db.execute(
                "SELECT domain, name FROM me_module WHERE nummer=?", (nummer,)
            ).fetchone()
            if not row:
                continue

            success = self._refine_me(nummer)
            if success:
                refined += 1
                if refined % 10 == 0:
                    self._log(f"  {refined}/{TOTAL_ME} ME refined...")

        self._log(f"═══ DONE: {refined}/{TOTAL_ME} ME refined ═══")
        self.db.close()
        return refined


# ─── Direct Start ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("╔══════════════════════════════════════════════╗")
    print("║  ME-SYSTEM — Autonomous Formula Refiner      ║")
    print("║  Extracts parameters from source texts       ║")
    print("║  No LLM. No API. Pure text extraction.       ║")
    print("╚══════════════════════════════════════════════╝\n")

    v = FormulaRefiner()
    count = v.refine_all()
    v.db.close()
    print(f"\n✅ {count}/94 ME enriched with specific parameters.\n")
