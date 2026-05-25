"""
ME-SYSTEM — Project Configuration
==================================
Central path resolution for all components.

Each project has its own data directory with:
  - me_state.db       (database)
  - txt_extracted/    (source texts)
  - analysis/         (analysis files)
  - logs/             (log files)

Path resolution (priority):
  1. Environment variable ME_PROJECT (absolute path)
  2. Current working directory (if it contains me_state.db)
  3. Default: ~/.me-system/default/

Usage: export ME_PROJECT=/path/to/project
"""
import os
import sys
from pathlib import Path


def get_project_dir() -> Path:
    """
    Auto-detect the ME project directory.

    1. ME_PROJECT env var → use this path
    2. CWD contains me_state.db → CWD is the project
    3. Fallback: ~/.me-system/default/
    """
    # 1. Environment variable
    env = os.environ.get("ME_PROJECT")
    if env:
        path = Path(env).expanduser().resolve()
        if path.exists() or path.parent.exists():
            return path

    # 2. Current directory (if it contains DB or me_core.py)
    cwd = Path.cwd()
    if (cwd / "me_state.db").exists() or (cwd / "me_core.py").exists():
        return cwd

    # 3. Fallback: ~/.me-system/default/
    return (Path.home() / ".me-system" / "default").resolve()


def get_db_path() -> Path:
    """Path to the ME database."""
    return get_project_dir() / "me_state.db"


def get_text_sources() -> Path:
    """Path to the source texts (txt_extracted)."""
    project = get_project_dir()
    # Try txt_extracted next to the project
    txt = project.parent / "txt_extracted"
    if txt.exists():
        return txt
    # Fallback: within the project itself
    return project / "txt_extracted"


def get_analysis_sources() -> Path:
    """Path to the analysis files."""
    project = get_project_dir()
    analysis = project.parent / "analysis"
    if analysis.exists():
        return analysis
    return project / "analysis"


def get_log_dir() -> Path:
    """Path to the log directory."""
    log_dir = get_project_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def get_log_file(name: str = "event_log.txt") -> Path:
    """Path to a log file."""
    return get_log_dir() / name


def add_to_syspath():
    """Add the project directory to sys.path (for imports)."""
    project = str(get_project_dir())
    if project not in sys.path:
        sys.path.insert(0, project)


def list_projects() -> list[dict]:
    """
    Find all known ME projects.
    Searches ~/.me-system/projects/ for directories containing me_state.db.
    """
    projects = []
    base = Path.home() / ".me-system" / "projects"
    if base.exists():
        for item in sorted(base.iterdir()):
            if item.is_dir():
                db = item / "me_state.db"
                if db.exists():
                    projects.append({
                        "name": item.name,
                        "path": str(item),
                        "db": str(db),
                    })
    return projects


def show_project_info():
    """Show the currently active project."""
    project = get_project_dir()
    db = get_db_path()
    print(f"\n── Active ME Project ──")
    print(f"  Directory: {project}")
    print(f"  Database: {db}")
    print(f"  Exists: {'✅' if db.exists() else '❌'}")

    if os.environ.get("ME_PROJECT"):
        print(f"  Set via: ME_PROJECT env var")
    elif (Path.cwd() / "me_state.db").exists():
        print(f"  Set via: current directory")
    else:
        print(f"  Set via: fallback")


# ─── Direct start ──────────────────────────────────────────────────────
if __name__ == "__main__":
    show_project_info()

    projects = list_projects()
    if projects:
        print(f"\n  All known projects:")
        for p in projects:
            print(f"    • {p['name']:20s} → {p['path']}")
