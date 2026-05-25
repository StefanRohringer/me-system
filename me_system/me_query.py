"""
Query Interface for Unknown ME — The Knowledge Gap Search
==========================================================

ME can be unknown. This module turns every knowledge gap
into an active search agent that:

1. Searches source texts for formulas
2. Cross-references finds
3. Queries the user when context is missing
4. Automatically translates found formulas into ME formulas

This is the heart of the system — the ME decipher themselves.
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, List
from me_core import ME, me_from_db, get_db, TOTAL_ME, CORE_ME
from me_constants import DOMAINS, ASPECTS
from me_config import get_text_sources, get_analysis_sources

# ─── Text Source Paths ──────────────────────────────────────────────────────
TEXT_SOURCES = get_text_sources()
ANALYSIS_SOURCES = get_analysis_sources()
SOURCE_FILES = list(TEXT_SOURCES.glob("*.txt")) + list(ANALYSIS_SOURCES.glob("*.md"))


class KnowledgeGapSearch:
    """
    Searches source texts for formulas for unknown ME.

    Each unknown ME has a search order:
      - Domain
      - Aspect
      - Search terms from domain + aspect
      - Relevance scoring of found passages
    """

    def __init__(self, db_conn=None):
        self.db = db_conn or get_db()
        self.results: List[dict] = []

    def all_knowledge_gaps(self) -> List[dict]:
        """Load all unknown ME from the DB."""
        rows = self.db.execute(
            "SELECT * FROM me_module WHERE known=0 ORDER BY nummer"
        ).fetchall()
        return [dict(r) for r in rows]

    def search_terms_for_me(self, me: dict) -> List[str]:
        """Derive search terms from domain and aspect."""
        terms = []

        # Domain keywords (configure per project)
        domain_map = {}

        # Domain terms
        dom = me.get("domain", "")
        for term in domain_map.get(dom, []):
            terms.append(term)
            terms.append(term.lower())

        # Aspect terms (configure per project)
        aspect = me.get("aspect_name", "")
        aspect_map = {}
        for term in aspect_map.get(aspect, []):
            terms.append(term)
            terms.append(term.lower())

        return list(set(terms))  # Remove duplicates

    def search_in_texts(self, me: dict, max_finds: int = 20) -> List[dict]:
        """Search terms in source files (Python re, robust)."""
        terms = self.search_terms_for_me(me)
        finds = []

        # Scan all .txt files in the text sources directory
        from me_config import get_text_sources
        txt_dir = get_text_sources()
        PRIO_FILES = sorted(txt_dir.glob("*.txt")) if txt_dir.exists() else []

        # Pattern from first 6 terms, case-insensitive
        pattern = re.compile(
            '|'.join(re.escape(b) for b in terms[:6]),
            re.IGNORECASE
        )

        for file_name in PRIO_FILES:
            file_path = TEXT_SOURCES / file_name
            if not file_path.exists():
                continue
            try:
                text = file_path.read_text(errors='ignore')
                for m in pattern.finditer(text):
                    if len(finds) >= max_finds:
                        break
                    start = max(0, m.start() - 80)
                    end = min(len(text), m.end() + 80)
                    context = text[start:end].replace('\n', ' ').strip()
                    line_num = text[:m.start()].count('\n') + 1

                    finds.append({
                        "file": file_name,
                        "term": m.group(),
                        "position": line_num,
                        "context": context,
                    })
            except Exception:
                continue

        return finds[:max_finds]

    def decipher_me(self, me_nummer: int) -> dict:
        """
        Decipher a single unknown ME.

        1. Derive search terms from domain/aspect
        2. Search source texts
        3. Score finds
        4. With enough finds: propose ME formula
        """
        me_row = self.db.execute(
            "SELECT * FROM me_module WHERE nummer=?", (me_nummer,)
        ).fetchone()

        if me_row is None:
            return {"error": f"ME {me_nummer} not found"}
        if me_row["known"]:
            return {"status": "already_known", "me": me_row["name"]}

        me_dict = dict(me_row)
        finds = self.search_in_texts(me_dict)

        # Calculate relevance
        relevance = min(10, len(finds) / 5) if finds else 1

        result = {
            "me": me_dict["name"],
            "nummer": me_nummer,
            "domain": me_dict["domain"],
            "aspect": me_dict["aspect_name"],
            "find_count": len(finds),
            "relevance": relevance,
            "top_finds": finds[:5],
            "status": "analyzed",
        }

        # At high relevance: generate formula proposal
        if relevance >= 5:
            result["formula_suggestion"] = self._generate_formula(me_dict, finds)

        # Save in DB
        self.db.execute("""
            INSERT OR REPLACE INTO me_knowledge_gaps
            (question, domain, relevance, status, found_in)
            VALUES (?, ?, ?, ?, ?)
        """, (
            f"ME_{me_nummer:02d}: {me_dict['name']}",
            me_dict["domain"],
            int(relevance),
            "analyzed",
            json.dumps([f["file"] for f in finds[:3]]) if finds else "",
        ))

        return result

    def _generate_formula(self, me: dict, finds: List[dict]) -> dict:
        """Derive an initial formula structure from finds."""
        # Extract most frequent terms
        all_words = []
        for f in finds:
            all_words.extend(f["context"].lower().split())

        # Simple formula structure
        formula = {
            "type": f"{me.get('domain', 'unknown')}_{me.get('aspect_name', 'analysis')}",
            "source": "text_analysis",
            "find_count": len(finds),
            "parameters": {
                "recognized_terms": list(set(all_words))[:20],
                "domain": me.get("domain"),
                "aspect": me.get("aspect_name"),
            },
            "note": "This formula was automatically derived from text finds. "
                      "Manual review and refinement required.",
        }
        return formula

    def decipher_all(self) -> List[dict]:
        """Analyze all unknown ME."""
        gaps = self.all_knowledge_gaps()
        results = []

        print(f"\nDeciphering {len(gaps)} knowledge gaps...")
        print(f"Searching {len(SOURCE_FILES)} source files...\n")

        for gap in gaps:
            result = self.decipher_me(gap["nummer"])
            results.append(result)

            if result.get("find_count", 0) > 0:
                print(f"  ME_{result['nummer']:02d}: {result['find_count']:3d} finds "
                      f"→ Relevance {result['relevance']:.1f}/10  [{result['me']}]")

        self.db.commit()
        return results

    def overview(self) -> dict:
        """Overview of all knowledge gaps by domain."""
        rows = self.db.execute("""
            SELECT domain, COUNT(*) as count,
                   SUM(CASE WHEN relevance >= 5 THEN 1 ELSE 0 END) as high_relevance,
                   SUM(CASE WHEN status='analyzed' THEN 1 ELSE 0 END) as analyzed
            FROM me_knowledge_gaps
            GROUP BY domain
        """).fetchall()

        return {
            "total": len(self.all_knowledge_gaps()),
            "by_domain": [
                {
                    "domain": r["domain"],
                    "count": r["count"],
                    "high_relevance": r["high_relevance"],
                    "analyzed": r["analyzed"],
                }
                for r in rows
            ],
        }

    def close(self):
        self.db.close()


# ─── Direct Search ──────────────────────────────────────────────────────────
def search_me(nummer: int):
    """Decipher a single ME and display it."""
    search = KnowledgeGapSearch()
    result = search.decipher_me(nummer)
    search.db.commit()

    print(f"\n{'='*60}")
    print(f"ME_{result['nummer']:02d}: {result['me']}")
    print(f"Domain: {result['domain']} | Aspect: {result['aspect']}")
    print(f"Finds: {result['find_count']} | Relevance: {result['relevance']:.1f}/10")
    print(f"{'='*60}")

    for find in result.get("top_finds", []):
        term = find["term"]
        context = find["context"]
        marked = context.replace(term, f"»{term}«")
        print(f"\n  [{find['file']}]")
        print(f"  ...{marked}...")

    formula = result.get("formula_suggestion")
    if formula:
        print(f"\n  → Formula proposal: {json.dumps(formula, indent=2, ensure_ascii=False)}")

    search.close()
    return result


if __name__ == "__main__":
    init_db()
    search = KnowledgeGapSearch()
    results = search.decipher_all()

    print(f"\n{'='*60}")
    overview = search.overview()
    print(f"Total knowledge gaps: {overview['total']}")
    print(f"\nBy domain:")
    for d in overview["by_domain"]:
        bar = "█" * d["high_relevance"] + "░" * (d["count"] - d["high_relevance"])
        print(f"  {d['domain']:25s} {bar} ({d['high_relevance']}/{d['count']})")

    search.close()
