#!/usr/bin/env python3
"""
ME-SYSTEM — Fully Autonomous Explorer Daemon
=============================================
Start: python3 me_explorer.py
Stop:  Ctrl+C or kill

Works completely autonomously:
  - Scans all knowledge gaps
  - Searches the text documents
  - Finds patterns → saves formula → triggers cycle
  - Runs endlessly, learns continuously

No LLM. No API. No Internet. No intervention needed.
"""

import sys
import json
import time
import signal
from datetime import datetime
from pathlib import Path

from me_config import get_project_dir, get_text_sources, get_log_file, add_to_syspath
add_to_syspath()

from me_core import init_db, get_db, me_from_db, TOTAL_ME, CORE_ME
from me_query import KnowledgeGapSearch
from me_trigger import trigger_cycle, cmd_status

LOG = get_log_file("explorer_log.txt")
FIND_THRESHOLD = 3       # Min. finds for auto-save
CYCLE_INTERVAL = 3       # Trigger a cycle every N discoveries
SCAN_PAUSE = 3           # Seconds between scans


class AutonomousExplorer:
    """
    Continuously scans all knowledge gaps.
    Once an ME has enough text finds → save → cycle.
    """

    def __init__(self):
        init_db()
        self.db = get_db()
        self.search = KnowledgeGapSearch()
        self.search.db = self.db  # Use same DB connection
        self.discoveries_total = 0
        self.discoveries_since_cycle = 0
        self.running = True

        signal.signal(signal.SIGINT, self._stop)
        signal.signal(signal.SIGTERM, self._stop)

    def _stop(self, signum, frame):
        self.running = False
        print("\n\nStopping Explorer...")

    def _log(self, msg: str):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{now}] {msg}"
        print(line, flush=True)
        with open(LOG, "a") as f:
            f.write(line + "\n")

    def _open_me(self) -> list:
        rows = self.db.execute(
            "SELECT * FROM me_module WHERE known=0 ORDER BY nummer"
        ).fetchall()
        return [dict(r) for r in rows]

    def _save_me(self, me_dict: dict, formula: dict, find_count: int):
        source = f"Autonomous Explorer — {find_count} text finds"
        self.db.execute("""
            UPDATE me_module SET
                known=1, status='known', formula=?,
                source=?, updated_at=CURRENT_TIMESTAMP
            WHERE nummer=?
        """, (
            json.dumps(formula, ensure_ascii=False),
            source,
            me_dict["nummer"],
        ))
        self.db.commit()

    def _scan(self) -> int:
        """
        ONE scan run: Checks ALL open ME.
        Returns: Number of new discoveries in this run.
        """
        open_list = self._open_me()
        if not open_list:
            self._log("🎉 ALL 94 ME DISCOVERED! System complete.")
            return 0

        new = 0
        for me_dict in open_list:
            if not self.running:
                break

            result = self.search.decipher_me(me_dict["nummer"])
            finds = result.get("find_count", 0)
            relevance = result.get("relevance", 0)

            if relevance >= 3 and finds >= FIND_THRESHOLD:
                formula = result.get("formula_suggestion", {})
                self._save_me(me_dict, formula, finds)
                new += 1
                self.discoveries_total += 1
                self.discoveries_since_cycle += 1

                self._log(
                    f"✅ NEW: ME_{me_dict['nummer']:02d} — "
                    f"{me_dict['name']} "
                    f"({finds} finds, Relevance {relevance}/10)"
                )

        return new

    def start(self):
        """Main loop — runs until all 94 ME found or stopped."""
        self._log("═══ AUTONOMOUS EXPLORER STARTED ═══")
        self._log(f"Find Threshold: {FIND_THRESHOLD} | Scan Pause: {SCAN_PAUSE}s")
        self._log(f"Cycle every {CYCLE_INTERVAL} discoveries")

        known_before = self.db.execute(
            "SELECT COUNT(*) FROM me_module WHERE known=1"
        ).fetchone()[0]
        self._log(f"Start: {known_before}/{TOTAL_ME} ME known")

        iteration = 0
        while self.running:
            iteration += 1

            known = self.db.execute(
                "SELECT COUNT(*) FROM me_module WHERE known=1"
            ).fetchone()[0]

            if known >= TOTAL_ME:
                self._log("🎉 ALL 94 ME DISCOVERED! System fully autonomous.")
                break

            if iteration % 10 == 1 or iteration <= 3:
                self._log(f"Scan #{iteration} — {known}/{TOTAL_ME} known")

            new = self._scan()

            if self.discoveries_since_cycle >= CYCLE_INTERVAL:
                self._log(f"⟳ Cycle Trigger ({self.discoveries_since_cycle} new ME)")
                trigger_cycle(f"auto_{self.discoveries_total}_discoveries")
                self.discoveries_since_cycle = 0

            if new == 0:
                time.sleep(SCAN_PAUSE * 2)
            else:
                time.sleep(SCAN_PAUSE)

        known_end = self.db.execute(
            "SELECT COUNT(*) FROM me_module WHERE known=1"
        ).fetchone()[0]

        self._log(f"═══ EXPLORER STOPPED ═══")
        self._log(f"Result: {known_before} → {known_end} ME ({known_end - known_before} new)")
        self._log(f"Total discoveries: {self.discoveries_total}")

        trigger_cycle("explorer_complete")
        self.search.close()
        self.db.close()


# ─── Direct Start ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("╔══════════════════════════════════════════════╗")
    print("║   ME-SYSTEM — Autonomous Explorer Daemon     ║")
    print("║   Search: Knowledge gaps in text sources    ║")
    print("║   No LLM. No API. Pure Pi-Power.             ║")
    print("╚══════════════════════════════════════════════╝")
    print(f"\nFind Threshold: {FIND_THRESHOLD} text hits")
    print(f"Cycle Trigger: Every {CYCLE_INTERVAL} discoveries")
    print(f"Log: {LOG}")
    print(f"\nPress Ctrl+C to stop.\n")

    explorer = AutonomousExplorer()
    explorer.start()
