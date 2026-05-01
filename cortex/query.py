#!/usr/bin/env python3
"""Query the Tango Cortex — keyword search (FTS5) and semantic search (sqlite-vec)."""
import os, sys, pathlib

_venv_dir = pathlib.Path.home() / ".venv-cortex"
_venv_py = _venv_dir / "bin" / "python3"
if _venv_py.exists() and pathlib.Path(sys.prefix) != _venv_dir:
    os.execv(str(_venv_py), [str(_venv_py)] + sys.argv)

try:
    import pysqlite3 as sqlite3  # macOS stdlib sqlite3 lacks extension loading
except ImportError:
    import sqlite3
import argparse

VAULT_DB = pathlib.Path.home() / ".cortex" / "vault.db"

def _connect():
    conn = sqlite3.connect(VAULT_DB)
    conn.row_factory = sqlite3.Row
    return conn

def keyword_search(query: str, limit: int = 10) -> list[dict]:
    """Full-text keyword search via SQLite FTS5."""
    conn = _connect()
    results = conn.execute("""
        SELECT d.id, d.title, d.content, d.source, d.year, d.type,
               rank
        FROM documents_fts fts
        JOIN documents d ON d.rowid = fts.rowid
        WHERE documents_fts MATCH ?
        ORDER BY rank
        LIMIT ?
    """, (query, limit)).fetchall()
    conn.close()
    return [dict(r) for r in results]

def semantic_search(query: str, limit: int = 10) -> list[dict]:
    """Vector similarity search via sqlite-vec."""
    import sqlite_vec
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("nomic-ai/nomic-embed-text-v1.5", trust_remote_code=True)
    # Prefix per nomic spec
    embedding = model.encode(f"search_query: {query}").tolist()

    conn = _connect()
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)

    results = conn.execute("""
        SELECT d.id, d.title, d.content, d.source, d.year, d.type,
               vec_documents.distance AS distance
        FROM vec_documents
        JOIN documents d ON d.rowid = vec_documents.rowid
        WHERE vec_documents.embedding MATCH ?
          AND k = ?
        ORDER BY distance
    """, (sqlite_vec.serialize_float32(embedding), limit)).fetchall()
    conn.close()
    return [dict(r) for r in results]

def search(query: str, mode: str = "semantic", limit: int = 10):
    """Unified search interface."""
    if mode == "keyword":
        results = keyword_search(query, limit)
    elif mode == "semantic":
        results = semantic_search(query, limit)
    elif mode == "both":
        kw = keyword_search(query, limit // 2)
        sem = semantic_search(query, limit // 2)
        # Deduplicate by id, keyword results first
        seen = set()
        results = []
        for r in kw + sem:
            if r["id"] not in seen:
                seen.add(r["id"])
                results.append(r)
    else:
        raise ValueError(f"Unknown mode: {mode}")

    return results

def status():
    """Print vault stats."""
    import sqlite_vec
    conn = _connect()
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    total = conn.execute("SELECT count(*) FROM documents").fetchone()[0]
    by_source = conn.execute("SELECT source, count(*) FROM documents GROUP BY source").fetchall()
    by_type = conn.execute("SELECT type, count(*) FROM documents GROUP BY type").fetchall()
    indexed = conn.execute("SELECT count(*) FROM vec_documents").fetchone()[0] \
        if conn.execute("SELECT name FROM sqlite_master WHERE name='vec_documents'").fetchone() else 0
    conn.close()
    print(f"Vault: {total} documents ({indexed} embedded)")
    for source, count in by_source:
        print(f"  {source}: {count}")
    for dtype, count in by_type:
        print(f"  {dtype}: {count}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Query the Tango Cortex")
    parser.add_argument("query", nargs="?", help="Search query")
    parser.add_argument("--mode", choices=["keyword", "semantic", "both"], default="semantic")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--status", action="store_true", help="Print vault stats")
    args = parser.parse_args()

    if args.status:
        status()
    elif args.query:
        results = search(args.query, args.mode, args.limit)
        for i, r in enumerate(results):
            print(f"\n--- [{i+1}] {r.get('title', 'Untitled')} ({r.get('source')}, {r.get('year')}) ---")
            content = r.get("content") or r.get("text") or ""
            print(content[:300])
    else:
        parser.print_help()
