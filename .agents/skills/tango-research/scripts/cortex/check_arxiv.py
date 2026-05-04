#!/usr/bin/env python3
"""For each Consensus paper in vault.db, ask arXiv if it has a match.

arXiv API is free, no auth. Match = title similarity ≥ 0.85 after normalization.
Prints per-paper YES/NO and a final count.
"""
import os, sys, pathlib

_venv_dir = pathlib.Path.home() / ".venv-cortex"
_venv_py = _venv_dir / "bin" / "python3"
if _venv_py.exists() and pathlib.Path(sys.prefix) != _venv_dir:
    os.execv(str(_venv_py), [str(_venv_py)] + sys.argv)

try:
    import pysqlite3 as sqlite3
except ImportError:
    import sqlite3
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher

VAULT_DB = pathlib.Path.home() / ".cortex" / "vault.db"
ARXIV_API = "http://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"


def normalize(s: str) -> str:
    s = re.sub(r"[^\w\s]", " ", s.lower())
    return " ".join(s.split())


def search_arxiv(title):
    safe = title.strip().rstrip(".")
    quoted = f'ti:"{safe}"'
    url = f"{ARXIV_API}?{urllib.parse.urlencode({'search_query': quoted, 'max_results': 1})}"
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            xml = resp.read().decode("utf-8")
    except Exception as e:
        return {"error": str(e)}
    root = ET.fromstring(xml)
    entry = root.find(f"{ATOM}entry")
    if entry is None:
        return None
    title_el = entry.find(f"{ATOM}title")
    id_el = entry.find(f"{ATOM}id")
    if title_el is None or id_el is None:
        return None
    return {"title": (title_el.text or "").strip(), "id": (id_el.text or "").strip()}


def main():
    conn = sqlite3.connect(VAULT_DB)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, title FROM documents WHERE source = 'consensus' ORDER BY id"
    ).fetchall()
    conn.close()

    print(f"Checking arXiv for {len(rows)} Consensus papers...\n")
    hits = []
    for i, row in enumerate(rows, 1):
        title = row["title"]
        result = search_arxiv(title)
        time.sleep(3.1)  # arXiv asks ≥3s between calls
        if not result:
            print(f"[{i:>2}/{len(rows)}] miss : {title[:70]}")
            continue
        if result.get("error"):
            print(f"[{i:>2}/{len(rows)}] err  : {result['error']}: {title[:60]}")
            continue
        sim = SequenceMatcher(None, normalize(title), normalize(result["title"])).ratio()
        if sim >= 0.85:
            hits.append({"orig": title, "arxiv_title": result["title"], "arxiv_id": result["id"], "sim": sim})
            print(f"[{i:>2}/{len(rows)}] HIT  ({sim:.2f}): {result['id']}")
            print(f"          {title[:90]}")
        else:
            print(f"[{i:>2}/{len(rows)}] no   ({sim:.2f}): top arxiv result didn't match")

    print(f"\n=== {len(hits)} of {len(rows)} papers found on arXiv ===")
    for h in hits:
        print(f"  {h['arxiv_id']}  ({h['sim']:.2f})  {h['orig'][:70]}")


if __name__ == "__main__":
    main()
