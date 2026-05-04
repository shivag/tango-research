#!/usr/bin/env python3
"""Ingest paper abstracts from Semantic Scholar into the Tango Cortex vault."""
import os, sys, pathlib

_venv_dir = pathlib.Path.home() / ".venv-cortex"
_venv_py = _venv_dir / "bin" / "python3"
if _venv_py.exists() and pathlib.Path(sys.prefix) != _venv_dir:
    os.execv(str(_venv_py), [str(_venv_py)] + sys.argv)

try:
    import pysqlite3 as sqlite3  # match init_db / reindex / query
except ImportError:
    import sqlite3
import requests
import time
import json
import argparse
from datetime import datetime, timezone

VAULT_DB = pathlib.Path.home() / ".cortex" / "vault.db"
S2_API = "https://api.semanticscholar.org/graph/v1"
FIELDS = "paperId,title,abstract,authors,year,externalIds,url"

def search_papers(query: str, limit: int = 100) -> list[dict]:
    """Search Semantic Scholar and return paper metadata."""
    papers = []
    offset = 0
    batch_size = min(limit, 100)  # S2 max per request

    while offset < limit:
        resp = requests.get(
            f"{S2_API}/paper/search",
            params={"query": query, "limit": batch_size, "offset": offset, "fields": FIELDS},
        )
        if resp.status_code == 429:
            print("  Rate limited, waiting 5s...")
            time.sleep(5)
            continue
        resp.raise_for_status()
        data = resp.json()
        batch = data.get("data", [])
        if not batch:
            break
        papers.extend(batch)
        offset += len(batch)
        print(f"  Fetched {len(papers)}/{limit} papers...")
        time.sleep(1.1)  # Respect rate limit

    return papers[:limit]

def ingest(query: str, limit: int = 100, judge: str = "manual", session: str = None):
    """Search S2, deduplicate, and write to vault.db."""
    conn = sqlite3.connect(VAULT_DB)

    papers = search_papers(query, limit)
    now = datetime.now(timezone.utc).isoformat()
    inserted = 0
    skipped = 0

    for paper in papers:
        if not paper.get("abstract"):
            skipped += 1
            continue

        doc_id = f"s2_{paper['paperId']}"

        # Skip if already in vault
        exists = conn.execute("SELECT 1 FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if exists:
            skipped += 1
            continue

        authors = json.dumps([a.get("name", "") for a in (paper.get("authors") or [])])

        conn.execute(
            "INSERT INTO documents (id, type, title, content, authors, year, source, source_id, url, ingested_at, ingested_by, session, tags, evidence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                doc_id,
                "abstract",
                paper.get("title", ""),
                paper["abstract"],
                authors,
                paper.get("year"),
                "semantic_scholar",
                paper.get("paperId"),
                paper.get("url", ""),
                now,
                f"judge:{judge}" if judge != "manual" else "manual",
                session,
                json.dumps([]),  # tags added later
                None,
            ),
        )
        inserted += 1

    conn.commit()
    total = conn.execute("SELECT count(*) FROM documents").fetchone()[0]
    conn.close()
    print(f"✓ Ingested {inserted} papers, skipped {skipped} (dupes/no abstract)")
    print(f"  Vault total: {total} documents")
    print(f"  Query: \"{query}\"")
    return inserted

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest papers from Semantic Scholar")
    parser.add_argument("query", help="Search query")
    parser.add_argument("--limit", type=int, default=100, help="Max papers to fetch")
    parser.add_argument("--judge", default="manual", help="Which judge requested this")
    parser.add_argument("--session", default=None, help="Tango session name")
    args = parser.parse_args()
    ingest(args.query, args.limit, args.judge, args.session)
