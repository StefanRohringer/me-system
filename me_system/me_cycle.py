"""
Cycle Engine — The 72-Step Pulse
================================

The Fate Paradox in Action:

  "Fate: The predetermined and unchangeable path...
   a chain of events that one can freely choose and change."
   — Every cycle is deterministic, every step is a free choice

The cycle IS fate — fixed, unchangeable, 72 steps.
Within each step, the MEs freely choose their actions.

The 72 steps correspond to:
  - 1° precession per step
  - 72 years = 1 Celestial Section (in the macro-cycle)
  - 72 seconds = 1 micro-cycle (for real-time systems)

The cycle ticks in the chosen time unit.
"""

import time
import json
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional
from me_core import ME, me_from_db, get_db, init_db
from me_constants import (
    CYCLE_STEPS, TOTAL_ME, DOMAIN_COUNT,
    ASPECTS_PER_DOMAIN, CORE_ME, DOMAINS, ASPECTS,
)


class CycleEngine:
    """
    The Cycle Engine — the beating heart of the ME system.

    Fate (fixed):  72 steps, order, structure
    Freedom (selectable): Which MEs are active, which parameters they set
    """

    def __init__(self, step_duration: float = 1.0, time_unit: str = "seconds"):
        """
        Args:
            step_duration: Duration of one step (in seconds for real-time,
                           or larger for simulated time)
            time_unit: 'seconds', 'minutes', 'hours', 'days'
        """
        self.step_duration = step_duration
        self.time_unit = time_unit
        self.current_step = 0
        self.current_cycle = 0
        self.started = None
        self.active = False
        self.active_me: list[int] = []  # Numbers of active MEs
        self.events: list[dict] = []

    @property
    def progress(self) -> float:
        """Progress within the current cycle (0.0 to 1.0)."""
        return self.current_step / CYCLE_STEPS

    @property
    def phase(self) -> str:
        """Current phase in the cycle (like seasons)."""
        quarter = CYCLE_STEPS // 4  # 18
        if self.current_step < quarter:
            return "rise"          # Steps 0-17:  New Moon — waxing
        elif self.current_step < 2 * quarter:
            return "noon"          # Steps 18-35: Full Moon — peak
        elif self.current_step < 3 * quarter:
            return "set"           # Steps 36-53: waning — reflection
        else:
            return "midnight"      # Steps 54-71: Dark — integration

    def start(self):
        """Start the cycle."""
        self.started = datetime.now()
        self.active = True
        self.current_step = 0
        self.current_cycle += 1
        self._log_cycle("start")
        print(f"\n{'='*60}")
        print(f"Cycle {self.current_cycle} started — {CYCLE_STEPS} steps")
        print(f"Phase: {self.phase}")
        print(f"Time unit: {self.time_unit}")
        print(f"Step duration: {self.step_duration}s")
        print(f"{'='*60}\n")

    def step(self, action_fn: Optional[Callable] = None) -> dict:
        """
        Execute one step in the cycle.

        Args:
            action_fn: Optional callback function executed per step.
                       Receives (step_number, phase, active_me).

        Returns:
            Result dict of the step
        """
        if not self.active:
            return {"error": "Cycle not active. Call start() first."}

        self.current_step = (self.current_step + 1) % CYCLE_STEPS
        step_results = {
            "step": self.current_step,
            "phase": self.phase,
            "cycle": self.current_cycle,
            "progress": f"{self.progress:.2%}",
            "active_me": len(self.active_me),
            "results": [],
        }

        # Process each active ME
        for me_nummer in self.active_me:
            me = me_from_db(me_nummer)
            if me is None or me.status == "knowledge_gap":
                continue

            input_data = {
                "step": self.current_step,
                "phase": self.phase,
                "time": datetime.now().isoformat(),
            }

            try:
                output_data = me.process(input_data)
                me.log("cycle_step",
                       input_data=json.dumps(input_data),
                       output_data=json.dumps(output_data),
                       cycle_step=self.current_step)
                step_results["results"].append(output_data)
            except Exception as e:
                step_results["results"].append({
                    "me": me.id_str,
                    "error": str(e),
                })

        # Execute optional callback
        if action_fn:
            action_fn(self.current_step, self.phase, self.active_me)

        # Log to database
        self._log_step(step_results)

        # Wait
        time.sleep(self.step_duration)

        return step_results

    def run(self, duration: Optional[int] = None,
            action_fn: Optional[Callable] = None):
        """
        Run the cycle continuously.
        """
        self.start()
        steps = 0

        try:
            while self.active:
                if duration and steps >= duration:
                    break

                result = self.step(action_fn)
                steps += 1

                # Short summary in proper rhythm
                if result["step"] % 6 == 0:
                    active_count = len([e for e in result["results"]
                                        if "error" not in e])
                    pct = min(100, (result["step"] / CYCLE_STEPS) * 100)
                    bar = '█' * int(pct // 10) + '░' * (10 - int(pct // 10))
                    print(f"  [{result['step']:2d}/{CYCLE_STEPS}] "
                          f"{bar} {result['phase']} "
                          f"({active_count} ME active)", flush=True)

                if result["step"] == 0:
                    self.current_cycle += 1
                    print(f"\n─── Cycle {self.current_cycle} complete ───\n", flush=True)

        except KeyboardInterrupt:
            print("\n\nCycle interrupted.", flush=True)
        finally:
            self.stop()

    def stop(self):
        """Cleanly stop the cycle."""
        self.active = False
        self._log_cycle("end")
        duration = (datetime.now() - self.started).total_seconds() if self.started else 0
        print(f"\nCycle stopped. Duration: {duration:.1f}s")

    def activate_me(self, numbers: list[int]):
        """Activate MEs for the next step."""
        valid = [n for n in numbers if 1 <= n <= TOTAL_ME]
        self.active_me = valid

    def activate_domain(self, domain: str):
        """Activate all MEs of a domain (all 7 aspects)."""
        if domain not in DOMAINS:
            raise ValueError(f"Unknown domain: {domain}")
        dom_idx = DOMAINS.index(domain)
        start = dom_idx * ASPECTS_PER_DOMAIN + 1
        self.active_me = list(range(start, start + ASPECTS_PER_DOMAIN))

    def activate_all_known(self):
        """Activate all known (not knowledge-gap) MEs."""
        db = get_db()
        rows = db.execute(
            "SELECT nummer FROM me_module WHERE known=1 AND status!='knowledge_gap'"
        ).fetchall()
        db.close()
        self.active_me = [r["nummer"] for r in rows]

    def _log_step(self, results: dict):
        """Log step results to the database."""
        db = ME._log_db if ME._log_db else get_db()
        db.execute("""
            INSERT INTO me_cycle (step, active_me, results)
            VALUES (?, ?, ?)
        """, (
            results["step"],
            json.dumps(self.active_me),
            json.dumps(results, ensure_ascii=False),
        ))
        db.commit()
        if ME._log_db is None:
            db.close()

    def _log_cycle(self, action: str):
        """Log cycle start/end."""
        pass  # Is implicitly logged via steps

    def status_report(self) -> dict:
        """Report current status of the cycle."""
        return {
            "cycle": self.current_cycle,
            "step": self.current_step,
            "phase": self.phase,
            "progress": f"{self.progress:.2%}",
            "active": self.active,
            "active_me": self.active_me,
            "time_unit": self.time_unit,
            "started": self.started.isoformat() if self.started else None,
        }


# ─── Helper functions ────────────────────────────────────────────────────────
def step_display(step: int, phase: str, active_me: list[int]):
    """Default callback for visual display of a step."""
    print(f"  [{step:2d}] {phase:12s} — {len(active_me)} ME active: {active_me[:5]}...")


if __name__ == "__main__":
    init_db()
    engine = CycleEngine(step_duration=0.1)
    engine.activate_all_known()
    engine.run(duration=24)  # One third-cycle (24/72 steps)
