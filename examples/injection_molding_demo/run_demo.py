#!/usr/bin/env python3
"""Run a self-contained ME-System demo inside a temporary project directory."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEMO_DIR = Path(__file__).resolve().parent
REPO_ROOT = DEMO_DIR.parents[1]


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="me_demo_") as tmp:
        project_dir = Path(tmp) / "project"
        shutil.copytree(DEMO_DIR / "txt_extracted", project_dir / "txt_extracted")

        env = dict(os.environ, ME_PROJECT=str(project_dir), PYTHONPATH=str(REPO_ROOT))
        for cmd in ("init", "status", "network", "search observe"):
            print(f"\n$ python3 -m me_system.me_trigger {cmd}")
            subprocess.run(
                [sys.executable, "-m", "me_system.me_trigger", *cmd.split()],
                env=env,
                check=True,
            )


if __name__ == "__main__":
    main()
