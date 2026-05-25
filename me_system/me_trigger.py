#!/usr/bin/env python3
"""
ME-SYSTEM — Command Trigger Interface
=======================================
Command-line interface for querying the ME knowledge network.
Supports both terminal and Telegram integration.

Commands:
  status       — System status overview
  network      — Network statistics
  top          — Top cross-domain connections
  cluster      — Cluster groups
  me <N>       — Show detail for an ME
  links <N>    — Show connections of an ME
  search <txt> — Full-text search in ME names/domains/formulas
  cycle        — Run a full cycle
  all          — List all 94 ME
  init         — Initialize a new project

  Legacy aliases (German): zyklus, netzwerk, suche, verb, alle still work
"""
import sys, json, os
from datetime import datetime
from pathlib import Path

# Ensure package directory is in sys.path (supports both -m and direct execution)
_pkg_dir = Path(__file__).parent.resolve()
if str(_pkg_dir) not in sys.path:
    sys.path.insert(0, str(_pkg_dir))

from me_config import get_project_dir, get_db_path, get_text_sources, get_log_file, add_to_syspath
add_to_syspath()

from me_core import ME, init_db, get_db, me_from_db, TOTAL_ME
from me_network import MESwarm
from me_cycle import CycleEngine
from me_constants import DOMAINS, ASPECTS


def cmd_status():
    """System status as compact overview."""
    init_db()
    db = get_db()

    known = db.execute("SELECT COUNT(*) FROM me_module WHERE known=1").fetchone()[0]
    refined = db.execute("SELECT COUNT(*) FROM me_module WHERE status='refined'").fetchone()[0]
    gaps = TOTAL_ME - known

    print(f"""
═══ ME-SYSTEM STATUS ═══
  Known: {known}/94 · Refined: {refined}/94 · Gaps: {gaps}
""")
    for d in DOMAINS:
        row = db.execute("SELECT COUNT(*) as c FROM me_module WHERE domain=?", (d,)).fetchone()
        bar_full = row['c'] // 2
        bar_empty = 7 - bar_full
        print(f"  {d:22s} {'█' * bar_full}{'░' * bar_empty} ({row['c']} ME)")

    # Show metasystem
    meta = db.execute("SELECT COUNT(*) FROM me_module WHERE domain='metasystem'").fetchone()[0]
    print(f"  {'metasystem':22s} {'█' * 5} ({meta} ME)")

    db.close()


def cmd_network():
    """Network statistics."""
    swarm = MESwarm()
    swarm.calculate_connections()
    swarm.build_clusters()
    stat = swarm.network_stats()
    swarm.close()

    sv = stat["strongest_connection"]
    print(f"""
═══ ME NETWORK ═══
  {stat['me_total']} ME · {stat['connections_found']} connections · Ø-score {stat['average_score']}
  Strongest: {sv['a']} ↔ {sv['b']} ({sv['a_domain']} / {sv['b_domain']}) score {sv['score']}
  Clusters: {stat['cluster_count']}

  Top cross-domain:
""")
    top = swarm.top_connections(10)
    for i, v in enumerate(top, 1):
        print(f"  {i}. {v['a']} ({v['a_domain']}) ↔ {v['b']} ({v['b_domain']}) — score {v['score']}")


def cmd_top(top_n: int = 10):
    """Top cross-domain connections."""
    swarm = MESwarm()
    swarm.calculate_connections()
    top = swarm.top_connections(top_n)
    swarm.close()

    print(f"\n═══ TOP {top_n} CROSS-DOMAIN CONNECTIONS ═══\n")
    for i, v in enumerate(top, 1):
        typ = ", ".join(t.split(":")[0] for t in v["types"][:2])
        print(f"  {i:2d}. {v['a']:6s} ({v['a_domain']:20s})")
        print(f"      ↔ {v['b']:6s} ({v['b_domain']:20s})")
        print(f"      score {v['score']:.3f} · {typ}")
        print()


def cmd_cluster():
    """Show clusters."""
    swarm = MESwarm()
    swarm.calculate_connections()
    cluster = swarm.build_clusters()
    swarm.close()

    print(f"\n═══ {len(cluster)} CLUSTERS ═══\n")
    for name, numbers in cluster.items():
        me_str = ", ".join(f"ME_{n:02d}" for n in numbers[:5])
        if len(numbers) > 5:
            me_str += f" ... (+{len(numbers) - 5})"
        print(f"  {name}")
        print(f"  → {me_str}\n")


def cmd_me(number: int):
    """Show detail for an ME."""
    init_db()
    me = me_from_db(number)
    if not me:
        print(f"ME_{number:02d} not found.")
        return

    # Get network connections
    swarm = MESwarm()
    swarm.calculate_connections()
    conns = swarm.connections_for(number, top_n=5)
    swarm.close()

    # Summarize parameters
    formula = me.formula or {}
    params = formula.get("parameter", {})
    finds = params.get("find_count", 0)
    sources = params.get("sources", [])
    keywords = list(set(
        v for val in params.values()
        if isinstance(val, list)
        for v in val if isinstance(v, str)
    ))[:8]

    print(f"""
═══ {me.id_str}: {me.name} ═══
  Domain: {me.domain} | Aspect: {me.aspect_name} | Status: {me.status}
  Source: {me.source or '—'}
  Finds: {finds} | Sources: {len(sources)}

  Keywords: {', '.join(keywords)}

  Top connections:
""")
    for i, v in enumerate(conns, 1):
        print(f"  {i}. {v['partner']:6s} ({v['partner_domain']}) → score {v['score']:.3f}")

    print(f"""
  Current state: {json.dumps(me.state, indent=2, ensure_ascii=False)[:300]}
""")


def cmd_links(number: int):
    """Show connections of an ME."""
    swarm = MESwarm()
    swarm.calculate_connections()
    conns = swarm.connections_for(number, top_n=10)
    swarm.close()

    print(f"\n═══ CONNECTIONS FOR ME_{number:02d} ═══\n")
    for i, v in enumerate(conns, 1):
        typ = ", ".join(t.split(":")[0] for t in v["types"][:2])
        print(f"  {i:2d}. {v['partner']:6s} ({v['partner_domain']:20s})")
        print(f"      {v['partner_aspect']} · score {v['score']:.3f} · {typ}")


def cmd_search(text: str):
    """Search in ME names, domains, aspects AND formula keywords."""
    init_db()
    db = get_db()
    text_lower = text.lower()

    rows = db.execute(
        "SELECT nummer, domain, aspect_name, name, status, formula FROM me_module ORDER BY nummer"
    ).fetchall()

    hits = []
    for r in rows:
        # Direct hits in name/domain/aspect
        direct = (text_lower in r["domain"] or
                  text_lower in r["aspect_name"] or
                  text_lower in r["name"].lower())

        # Hits in formula keywords
        in_formula = False
        if r["formula"]:
            try:
                formula = json.loads(r["formula"])
                params = formula.get("parameter", {})
                for key, val in params.items():
                    if isinstance(val, list):
                        for v in val:
                            if text_lower in str(v).lower():
                                in_formula = True
                                break
                    elif isinstance(val, str) and text_lower in val.lower():
                        in_formula = True
                    if in_formula:
                        break
            except (json.JSONDecodeError, TypeError):
                pass

        if direct or in_formula:
            hits.append((r, in_formula))

    db.close()

    print(f"\n═══ SEARCH: \"{text}\" — {len(hits)} hits ═══\n")
    for r, in_formula in hits[:20]:
        badge = "✅" if r["status"] in ("known", "refined") else "❌"
        source = " [formula]" if in_formula else ""
        print(f"  {badge} ME_{r['nummer']:02d} | {r['domain']:22s} | {r['aspect_name']:12s} | {r['name']}{source}")
    if len(hits) > 20:
        print(f"  ... and {len(hits) - 20} more")


def cmd_all():
    """List all 94 ME."""
    init_db()
    db = get_db()
    rows = db.execute(
        "SELECT nummer, domain, aspect_name, status FROM me_module ORDER BY nummer"
    ).fetchall()
    db.close()

    current_domain = ""
    for r in rows:
        if r["domain"] != current_domain:
            current_domain = r["domain"]
            print(f"\n── {current_domain} ──")
        badge = "✅" if r["status"] in ("known", "refined") else "❌"
        print(f"  {badge} ME_{r['nummer']:02d} · {r['aspect_name']:12s}")


def cmd_init():
    """Initialize a new ME project."""
    from me_config import get_project_dir, get_db_path
    project = get_project_dir()
    db = get_db_path()

    # Create project directory
    project.mkdir(parents=True, exist_ok=True)

    # Initialize DB
    init_db()
    from me_core import create_all_me
    create_all_me()

    print(f"\n═══ NEW ME PROJECT INITIALIZED ═══")
    print(f"  Directory: {project}")
    print(f"  Database: {db}")
    print(f"  ME initialized: 94/94")
    print(f"\nStart with: python3 -m me_system.me_trigger me 1")


def trigger_cycle(source: str = "manual"):
    """
    Trigger a full ME cycle from external code.
    Used by the explorer daemon and Telegram interface.
    """
    init_db()
    engine = CycleEngine(step_duration=0.05)
    db = get_db()
    known = db.execute(
        "SELECT nummer FROM me_module WHERE known=1 AND status!='knowledge_gap'"
    ).fetchall()
    db.close()
    numbers = [r["nummer"] for r in known]
    engine.active_me = numbers
    engine.start()
    results = []
    for _ in range(12):
        r = engine.step()
        results.append(r)
    engine.stop()
    ME.flush_log()
    return {
        "source": source,
        "me_count": len(numbers),
        "phase": results[-1]["phase"] if results else "none",
    }


def main():
    """Main entry point with optional -p/--project parameter."""
    import os as _os

    # Parse -p/--project parameter
    rest_args = []
    skip_next = False
    for i, arg in enumerate(sys.argv[1:]):
        if skip_next:
            skip_next = False
            continue
        if arg in ("-p", "--project"):
            if i + 1 < len(sys.argv) - 1:
                _os.environ["ME_PROJECT"] = sys.argv[i + 2]
                skip_next = True
        else:
            rest_args.append(arg)

    # Reload config with new path
    import importlib
    import me_config
    importlib.reload(me_config)
    me_config.add_to_syspath()

    if not rest_args:
        print("Usage:")
        print("  me_trigger.py [-p <project>] status")
        print("  me_trigger.py [-p <project>] network")
        print("  me_trigger.py [-p <project>] top [N]")
        print("  me_trigger.py [-p <project>] cluster")
        print("  me_trigger.py [-p <project>] me <number>")
        print("  me_trigger.py [-p <project>] links <number>")
        print("  me_trigger.py [-p <project>] search <text>")
        print("  me_trigger.py [-p <project>] cycle")
        print("  me_trigger.py [-p <project>] init")
        print("  me_trigger.py [-p <project>] all")
        print("")
        print("Without -p: uses current directory, ME_PROJECT env, or fallback")
        print("")
        print("Legacy aliases: zyklus=cycle, netzwerk=network, suche=search, verb=links, alle=all")
        return

    cmd = rest_args[0]

    # Strip me_ prefix if present
    if cmd.startswith("me_"):
        cmd = cmd[3:]

    if cmd in ("help", "h", "?"):
        print("Commands: status, network, top, cluster, me <N>, links <N>, search <txt>, cycle, all, init")
        return

    # Map legacy German aliases to English
    alias_map = {
        "netzwerk": "network",
        "suche": "search",
        "verb": "links",
        "zyklus": "cycle",
        "alle": "all",
    }
    cmd = alias_map.get(cmd, cmd)

    if cmd == "status":
        cmd_status()
    elif cmd == "network":
        cmd_network()
    elif cmd == "top":
        n = int(rest_args[1]) if len(rest_args) > 1 else 10
        cmd_top(n)
    elif cmd == "cluster":
        cmd_cluster()
    elif cmd == "me":
        if len(rest_args) < 2:
            print("ME number required: me_trigger.py me 5")
            return
        cmd_me(int(rest_args[1]))
    elif cmd == "links":
        if len(rest_args) < 2:
            print("ME number required: me_trigger.py links 29")
            return
        cmd_links(int(rest_args[1]))
    elif cmd == "search":
        if len(rest_args) < 2:
            print("Search text required: me_trigger.py search formula")
            return
        cmd_search(" ".join(rest_args[1:]))
    elif cmd == "cycle":
        res = trigger_cycle("terminal")
        print(f"\nCycle: {res['me_count']} ME · phase {res['phase']}")
    elif cmd == "all":
        cmd_all()
    elif cmd == "init":
        cmd_init()
    else:
        print(f"Unknown command: {cmd}")
        print("Try: status, network, top, cluster, me, links, search, cycle, all, init")


if __name__ == "__main__":
    main()
