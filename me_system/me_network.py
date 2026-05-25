#!/usr/bin/env python3
"""
ME NETWORK — Cross-Connection Engine
=====================================
Finds cross-connections between all 94 ME formulas.

Each ME has domain-specific parameters (keywords, sources,
aspect functions). This module compares ALL 94 ME pairwise
and calculates connection strengths — deterministic, no ML.

Connection types:
  - SAME_DOMAIN     → Same domain (7 aspects of one domain)
  - CROSS_DOMAIN    → Different domains, same aspect
  - KEYWORD_OVERLAP → Same keywords in parameters
  - SOURCE_OVERLAP  → Same source files
  - ASPECT_CHAIN    → Destiny-paradox chain (observe→understand→formulate→...)
  - MASTER_NUMBER   → Connection via master numbers (7, 12, 72, 94, 360, 3600)
"""
import json
import sqlite3
import sys
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime
from typing import Optional

# ─── Paths ─────────────────────────────────────────────────────────────
ME_DIR = Path(__file__).parent
DB_PATH = ME_DIR / "me_state.db"

from me_core import get_db, TOTAL_ME, CORE_ME, DOMAINS, ASPECTS
from me_constants import ASPECTS_PER_DOMAIN, MASTER_NUMBERS


class MESwarm:
    """
    The ME swarm — all 94 ME as a networked system.
    Each ME knows its neighbors.
    """

    def __init__(self):
        self.db = get_db()
        self.all_me = self._load_all()
        self.connections: list[dict] = []
        self.cluster: dict[str, list[int]] = defaultdict(list)

    def _load_all(self) -> list[dict]:
        """Load all 94 ME from the database."""
        rows = self.db.execute(
            "SELECT nummer, domain, aspect_name, name, formula, status "
            "FROM me_module ORDER BY nummer"
        ).fetchall()
        me_list = []
        for r in rows:
            me_list.append({
                "nummer": r["nummer"],
                "domain": r["domain"],
                "aspect": r["aspect_name"],
                "name": r["name"],
                "formula": json.loads(r["formula"]) if r["formula"] else {},
                "status": r["status"],
            })
        return me_list

    def _parameter_words(self, me: dict) -> set[str]:
        """Extract all keywords from an ME's parameters."""
        words = set()
        formula = me.get("formula", {})
        params = formula.get("parameter", {})
        for key, value in params.items():
            if isinstance(value, list):
                for v in value:
                    if isinstance(v, str):
                        words.add(v.lower())
            elif isinstance(value, str):
                words.add(value.lower())
            # Also parameter names as keywords
            words.add(key.lower())
        return words

    def _sources_of_me(self, me: dict) -> set[str]:
        """Source files of an ME."""
        formula = me.get("formula", {})
        params = formula.get("parameter", {})
        sources = params.get("sources", [])
        if isinstance(sources, list):
            return set(sources)
        return set()

    def calculate_connections(self, min_score: float = 0.1) -> list[dict]:
        """
        Pairwise comparison of ALL 94 ME.
        Calculates connection strength (0.0 - 1.0) for each pair.
        """
        self.connections = []
        n = len(self.all_me)

        for i in range(n):
            for j in range(i + 1, n):
                a = self.all_me[i]
                b = self.all_me[j]
                score = 0.0
                types = []

                # --- 1. Same domain (7-group) ---
                if a["domain"] == b["domain"]:
                    score += 0.30
                    types.append("same_domain")

                # --- 2. Same aspect (cross-domain) ---
                if a["aspect"] == b["aspect"]:
                    score += 0.15
                    types.append("same_aspect")

                # --- 3. Keyword overlap ---
                wa = self._parameter_words(a)
                wb = self._parameter_words(b)
                if wa and wb:
                    overlap = wa & wb
                    if overlap:
                        overlap_score = len(overlap) / max(len(wa), len(wb), 1)
                        score += overlap_score * 0.25
                        types.append(f"keyword_overlap:{len(overlap)}")

                # --- 4. Same sources ---
                qa = self._sources_of_me(a)
                qb = self._sources_of_me(b)
                if qa and qb:
                    q_overlap = qa & qb
                    if q_overlap:
                        q_score = len(q_overlap) / max(len(qa), len(qb), 1)
                        score += q_score * 0.15
                        types.append(f"source_overlap:{len(q_overlap)}")

                # --- 5. Aspect chain (destiny-paradox) ---
                aspect_chain = {
                    "observe": "understand",
                    "understand": "formulate",
                    "formulate": "decide",
                    "decide": "act",
                    "act": "check",
                    "check": "learn",
                    "learn": "observe",
                }
                if a["aspect"] == aspect_chain.get(b["aspect"]):
                    score += 0.10
                    types.append("aspect_chain")
                elif b["aspect"] == aspect_chain.get(a["aspect"]):
                    score += 0.10
                    types.append("aspect_chain")

                # --- 6. Metasystem connection ---
                if a["domain"] == "metasystem" or b["domain"] == "metasystem":
                    score += 0.05
                    types.append("metasystem_link")

                # --- 7. Master number complement ---
                if (a["aspect"] in ["formulate", "check"] and
                        b["aspect"] in ["observe", "learn"]):
                    score += 0.05
                    types.append("master_complement")

                if score >= min_score:
                    connection = {
                        "a": f"ME_{a['nummer']:02d}",
                        "b": f"ME_{b['nummer']:02d}",
                        "a_name": a["name"],
                        "b_name": b["name"],
                        "a_domain": a["domain"],
                        "b_domain": b["domain"],
                        "a_aspect": a["aspect"],
                        "b_aspect": b["aspect"],
                        "score": round(score, 3),
                        "types": types,
                    }
                    self.connections.append(connection)

        # Sort by strength
        self.connections.sort(key=lambda v: v["score"], reverse=True)
        return self.connections

    def _find_me(self, number: int) -> Optional[dict]:
        """Find an ME by number."""
        for me in self.all_me:
            if me["nummer"] == number:
                return me
        return None

    def connections_for(self, number: int, top_n: int = 15) -> list[dict]:
        """All connections for a specific ME."""
        key = f"ME_{number:02d}"
        connected = []
        for v in self.connections:
            if v["a"] == key:
                connected.append({
                    "partner": v["b"],
                    "partner_name": v["b_name"],
                    "partner_domain": v["b_domain"],
                    "partner_aspect": v["b_aspect"],
                    "score": v["score"],
                    "types": v["types"],
                })
            elif v["b"] == key:
                connected.append({
                    "partner": v["a"],
                    "partner_name": v["a_name"],
                    "partner_domain": v["a_domain"],
                    "partner_aspect": v["a_aspect"],
                    "score": v["score"],
                    "types": v["types"],
                })
        connected.sort(key=lambda x: x["score"], reverse=True)
        return connected[:top_n]

    def build_clusters(self, min_cross_score: float = 0.20) -> dict[str, list[int]]:
        """
        Multi-level clustering with fragment merging.

        Step 1: Cross-domain graph (only cross-domain, threshold)
        Step 2: Sub-clusters by domain
        Step 3: Fragments (1-4 ME) merged into their domain's main group
        Step 4: Isolated domains → full 7-clusters
        Step 5: Better names — strongest cross-partners weighted
        """
        if not self.connections:
            self.calculate_connections()

        # ─── Step 1: Cross-domain graph ──────────────────────────────
        cross_strong = [
            v for v in self.connections
            if v["a_domain"] != v["b_domain"]
            and v["score"] >= min_cross_score
        ]

        parent = {}
        for v in cross_strong:
            for node in [v["a"], v["b"]]:
                if node not in parent:
                    parent[node] = node

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(x, y):
            rx, ry = find(x), find(y)
            if rx != ry:
                parent[ry] = rx

        for v in cross_strong:
            union(v["a"], v["b"])

        cluster_map = defaultdict(list)
        for node in parent:
            cluster_map[find(node)].append(node)

        # ─── Step 2: Sub-clusters by domain ────────────────────────
        sub = []
        for root, members in cluster_map.items():
            dom_groups = defaultdict(list)
            for m in members:
                num = int(m.replace("ME_", ""))
                me = self._find_me(num)
                if me:
                    dom_groups[me["domain"]].append(num)
            for dom, nums in sorted(dom_groups.items()):
                sub.append((dom, sorted(nums)))

        # ─── Step 3: Fragment merging ─────────────────────────
        main_group = {}  # dom -> index
        for idx, (dom, nums) in enumerate(sub):
            if dom not in main_group or len(nums) > len(sub[main_group[dom]][1]):
                main_group[dom] = idx

        # Small fragments (<= 4 ME) merged into main group
        merge_indices = set()
        for idx, (dom, nums) in enumerate(sub):
            if dom in main_group and idx != main_group[dom] and len(nums) <= 4:
                main_idx = main_group[dom]
                sub[main_idx] = (dom, sorted(sub[main_idx][1] + nums))
                merge_indices.add(idx)

        sub = [s for i, s in enumerate(sub) if i not in merge_indices]

        # ─── Steps 4 + 5: Names & isolated domains ───────────────────
        cluster_dict = {}
        cluster_idx = 0
        clustered = set()

        for dom, nums in sub:
            cluster_idx += 1
            partner = self._weighted_cross_partner(nums, cross_strong)
            if partner:
                top2 = [p for p, _ in partner[:2]]
                name = f"Cluster {cluster_idx}: {dom.capitalize()} ↔ {', '.join(top2)} [{len(nums)} ME]"
            else:
                name = f"Cluster {cluster_idx}: {dom.capitalize()} [{len(nums)} ME]"
            cluster_dict[name] = nums
            for n in nums:
                clustered.add(n)

        # Isolated domains (whole 7-groups without cross >= threshold)
        for dom in DOMAINS:
            rest = sorted([
                me["nummer"] for me in self.all_me
                if me["domain"] == dom and me["nummer"] not in clustered
            ])
            if rest:
                cluster_idx += 1
                name = f"Cluster {cluster_idx}: {dom.capitalize()} [isolated, {len(rest)} ME]"
                cluster_dict[name] = rest
                for n in rest:
                    clustered.add(n)

        # Remaining metasystem ME
        meta = sorted([
            me["nummer"] for me in self.all_me
            if me["domain"] == "metasystem" and me["nummer"] not in clustered
        ])
        if meta:
            cluster_idx += 1
            name = f"Cluster {cluster_idx}: Metasystem [isolated, {len(meta)} ME]"
            cluster_dict[name] = meta

        self.cluster = dict(sorted(cluster_dict.items()))
        return self.cluster

    def _weighted_cross_partner(self, numbers: list[int],
                                  cross_conn: list[dict]) -> list[tuple[str, float]]:
        """Strongest cross-domain partners of an ME group (weighted by score)."""
        search_keys = {f"ME_{n:02d}" for n in numbers}
        scores: dict[str, float] = defaultdict(float)
        for v in cross_conn:
            if v["a"] in search_keys:
                scores[v["b_domain"]] += v["score"]
            elif v["b"] in search_keys:
                scores[v["a_domain"]] += v["score"]
        return sorted(scores.items(), key=lambda x: -x[1])

    def top_connections(self, top_n: int = 20) -> list[dict]:
        """The strongest cross-domain connections."""
        if not self.connections:
            self.calculate_connections()

        # Only cross-domain
        cross = [v for v in self.connections
                 if v["a_domain"] != v["b_domain"]]
        return cross[:top_n]

    def network_stats(self) -> dict:
        """Statistics over the entire ME network."""
        if not self.connections:
            self.calculate_connections()

        # Connections per domain
        dom_stats = defaultdict(lambda: {"me": 0, "connections": 0, "avg_score": 0.0})
        for me in self.all_me:
            dom_stats[me["domain"]]["me"] += 1

        total_score = 0
        for v in self.connections:
            total_score += v["score"]
            for key in [v["a_domain"], v["b_domain"]]:
                dom_stats[key]["connections"] += 1

        average = total_score / len(self.connections) if self.connections else 0

        # Aspect distribution
        aspect_dist = Counter()
        for me in self.all_me:
            aspect_dist[me["aspect"]] += 1

        return {
            "me_total": len(self.all_me),
            "connections_found": len(self.connections),
            "average_score": round(average, 3),
            "strongest_connection": self.connections[0] if self.connections else None,
            "domains": {
                d: f"{s['me']} ME, {s['connections']} connections"
                for d, s in sorted(dom_stats.items())
            },
            "aspect_distribution": dict(aspect_dist.most_common()),
            "cluster_count": len(self.cluster) if self.cluster else 0,
        }

    def close(self):
        self.db.close()


# ─── CLI / Telegram Interface ──────────────────────────────────────────
def show_top_connections(top: int = 10):
    """Display top connections."""
    swarm = MESwarm()
    swarm.calculate_connections()
    top_v = swarm.top_connections(top)

    print(f"\n═══ TOP {top} CROSS-DOMAIN CONNECTIONS ═══\n")
    for i, v in enumerate(top_v, 1):
        typ_str = ", ".join(t.split(":")[0] for t in v["types"][:3])
        print(f"  {i:2d}. {v['a']:6s} ({v['a_domain']:20s}) ↔ {v['b']:6s} ({v['b_domain']:20s})")
        print(f"       Score: {v['score']:.3f} | Types: {typ_str}")

    stat = swarm.network_stats()
    print(f"\n  Network: {stat['me_total']} ME, {stat['connections_found']} connections")
    print(f"  Ø-Score: {stat['average_score']}")
    swarm.close()


def show_clusters():
    """Display clusters."""
    swarm = MESwarm()
    swarm.calculate_connections()
    cluster = swarm.build_clusters()

    print(f"\n═══ ME CLUSTERS (TOPIC GROUPS) ═══\n")
    for name, numbers in cluster.items():
        print(f"  {name}")
        print(f"     ME: {', '.join(f'ME_{n:02d}' for n in numbers)}")

    stat = swarm.network_stats()
    print(f"\n  {stat['cluster_count']} clusters from {stat['me_total']} ME")
    swarm.close()


def show_me_connections(number: int):
    """Connections for a single ME."""
    swarm = MESwarm()
    swarm.calculate_connections()
    me = swarm._find_me(number)
    if not me:
        print(f"ME_{number:02d} not found.")
        swarm.close()
        return

    conns = swarm.connections_for(number, top_n=10)

    print(f"\n═══ ME_{number:02d}: {me['name']} — CONNECTIONS ═══")
    print(f"  Domain: {me['domain']} | Aspect: {me['aspect']}\n")

    for i, v in enumerate(conns, 1):
        typ_str = ", ".join(t.split(":")[0] for t in v["types"][:3])
        print(f"  {i:2d}. {v['partner']:6s} ({v['partner_domain']:20s}) → Score {v['score']:.3f}")
        print(f"       {typ_str}")

    swarm.close()


def show_network_stats():
    """Full network statistics."""
    swarm = MESwarm()
    swarm.calculate_connections()
    swarm.build_clusters()
    stat = swarm.network_stats()

    print(f"\n═══ ME NETWORK — STATISTICS ═══\n")
    print(f"  Total ME:         {stat['me_total']}")
    print(f"  Connections:      {stat['connections_found']}")
    print(f"  Ø Connection Score: {stat['average_score']}")
    if stat["strongest_connection"]:
        sv = stat["strongest_connection"]
        print(f"  Strongest: {sv['a']} ↔ {sv['b']} ({sv['score']})")
    print(f"  Clusters:         {stat['cluster_count']}")

    print(f"\n  Domains:")
    for d, s in sorted(stat["domains"].items()):
        print(f"    {d:22s} → {s}")

    print(f"\n  Aspect Distribution:")
    for a, c in stat["aspect_distribution"].items():
        bar = "█" * c + "░" * (7 - c)
        print(f"    {a:12s} {bar} ({c} ME)")

    swarm.close()


# ─── Direct start ──────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="ME Network: Cross-connections")
    parser.add_argument("action", nargs="?", default="stats",
                        choices=["stats", "top", "cluster", "me"])
    parser.add_argument("number", nargs="?", type=int, default=None)
    args = parser.parse_args()

    if args.action == "top":
        show_top_connections(15)
    elif args.action == "cluster":
        show_clusters()
    elif args.action == "me":
        if args.number:
            show_me_connections(args.number)
        else:
            print("Please specify ME number: python3 me_network.py me 5")
    else:
        show_network_stats()
