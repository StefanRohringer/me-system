#!/usr/bin/env python3
"""
ME-System Autonomous Cycle Daemon
=================================
Runs without LLM, without API, without Internet.
Pure Python + SQLite.

Usage:
    python3 me_daemon.py           # Single cycle (12 steps)
    python3 me_daemon.py --loop    # Infinite loop (restart after each cycle)
    python3 me_daemon.py --once    # One step, then exit

Configuration:
    STEP_DURATION  = Seconds between steps (Default: 3600 = 1 hour)
    STEPS_PER_CYCLE = Steps per cycle (72 = full cycle)
"""

import sys
import time
from datetime import datetime
from pathlib import Path

from me_config import get_project_dir, get_log_file, add_to_syspath
add_to_syspath()

from me_core import ME, init_db, get_db, TOTAL_ME
from me_cycle import CycleEngine

# ─── Configuration ─────────────────────────────────────────────────────────
STEP_DURATION = 60       # Seconds between steps (60 = 1/minute)
STEPS = 12               # Steps per run (12 = one-sixth cycle)
LOG_FILE = get_log_file("cycle_log.txt")


def cycle_run():
    """One cycle run: 12 steps, log results."""
    init_db()
    engine = CycleEngine(step_duration=0.1)
    engine.activate_all_known()

    results = []
    engine.start()

    for i in range(STEPS):
        r = engine.step()
        results.append(r)

    engine.stop()
    ME.flush_log()

    # Write log
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    active = len([e for e in results[-1]["results"] if "error" not in e])
    errors = len([e for e in results[-1]["results"] if "error" in e])

    with open(LOG_FILE, "a") as f:
        f.write(f"[{now}] Cycle-Step {results[-1]['step']:2d}/72  "
                f"Phase: {results[-1]['phase']:12s}  "
                f"ME: {active}/{len(engine.active_me)} active  "
                f"Errors: {errors}\n")

    print(f"[{now}] {results[-1]['step']:2d}/72 {results[-1]['phase']} "
          f"→ {active} ME, {errors} Errors")

    # Update status in DB
    db = get_db()
    known = db.execute("SELECT COUNT(*) FROM me_module WHERE known=1").fetchone()[0]
    db.execute("""
        INSERT INTO me_cycle (step, active_me, results, timestamp)
        VALUES (?, ?, ?, ?)
    """, (
        now,
        str(engine.active_me),
        f"AUTO: {active} ME active, {errors} Errors, {known}/{TOTAL_ME} known",
        now,
    ))
    db.commit()
    db.close()


def main_mode(mode: str):
    """Main program."""
    print(f"╔═══════════════════════════════════╗")
    print(f"║  ME-SYSTEM — Autonomous Daemon    ║")
    print(f"║  No LLM. No API. Offline.        ║")
    print(f"╚═══════════════════════════════════╝")
    print(f"\nMode: {mode}")
    print(f"Steps: {STEPS}")
    print(f"Log: {LOG_FILE}\n")

    if mode == "once":
        cycle_run()

    elif mode == "loop":
        print(f"Infinite loop started. Interval: {STEP_DURATION}s")
        print(f"Press Ctrl+C to stop.\n")
        try:
            while True:
                cycle_run()
                time.sleep(STEP_DURATION)
        except KeyboardInterrupt:
            print("\nDaemon stopped.")

    else:
        # Single full cycle
        init_db()
        engine = CycleEngine(step_duration=0.1)
        engine.activate_all_known()
        engine.run(duration=STEPS)


if __name__ == "__main__":
    mode = "default"
    if "--loop" in sys.argv:
        mode = "loop"
    elif "--once" in sys.argv:
        mode = "once"
    main_mode(mode)
