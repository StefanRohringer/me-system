"""Smoke and invariant tests for the zero-dependency ME-System framework."""

from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "me_system"))

import me_constants  # noqa: E402


def _run_cli(project_dir: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, ME_PROJECT=str(project_dir), PYTHONPATH=str(ROOT))
    return subprocess.run(
        [sys.executable, "-m", "me_system.me_trigger", *args],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )


def test_constants_define_94_metasystem_units() -> None:
    assert me_constants.DOMAIN_COUNT == 12
    assert me_constants.ASPECTS_PER_DOMAIN == 7
    assert me_constants.CORE_ME == 84
    assert me_constants.CROSS_ME == 10
    assert me_constants.TOTAL_ME == 94
    assert len(me_constants.DOMAINS) == 12
    assert len(me_constants.ASPECTS) == 7


def test_init_status_network_and_search_end_to_end(tmp_path: Path) -> None:
    demo_src = ROOT / "examples" / "injection_molding_demo" / "txt_extracted"
    project_dir = tmp_path / "demo_project"
    shutil.copytree(demo_src, project_dir / "txt_extracted")

    _run_cli(project_dir, "init")
    db_path = project_dir / "me_state.db"
    assert db_path.exists()

    with sqlite3.connect(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM me_module").fetchone()[0]
    assert count == 94

    status = _run_cli(project_dir, "status")
    assert "ME-SYSTEM STATUS" in status.stdout

    network = _run_cli(project_dir, "network")
    assert "ME NETWORK" in network.stdout
    assert "94 ME" in network.stdout

    search = _run_cli(project_dir, "search", "observe")
    assert "SEARCH" in search.stdout
    assert "hits" in search.stdout
