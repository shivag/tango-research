# Tango Cortex: Implementation Spec

> **What this is:** A complete spec for adding persistent knowledge management to the
> Tango Research ecosystem. Hand this to Claude Code (or any agent) and it should be
> able to execute the build without additional context.
>
> **What it produces:** An extension to the existing `tango-research` SKILL.md that
> gives the adversarial loop a growing, searchable memory across sessions.

---

## Architecture Overview

### The Existing System (unchanged)
`skills/tango-research/SKILL.md` — an adversarial research loop where the Driver
proposes patches to `arena.md`, Gemini acts as Critic, and all quantitative claims
are verified by executable Spike scripts. This is untouched.

### What We're Adding

1. **`~/.cortex/vault.db`** — A SQLite database that stores all knowledge (paper
   abstracts, session findings, web snippets) with full lineage metadata. This is the
   source of truth. It lives outside the repo so it persists across projects.

2. **`~/.cortex/index/`** — A LanceDB vector index derived from vault.db. Rebuildable
   at any time via `cortex/reindex.py`. Disposable.

3. **`cortex/judges/*.md`** — Persona definition files (YAML frontmatter + system prompt)
   that define domain experts and the Catalyst. These are committed to git.

4. **Extensions to SKILL.md** — New steps in Phase 0 (seed cortex, query it) and
   Phase 2 (write findings back) of the existing tango-research skill.

### Storage Layout

```
~/.cortex/
├── vault.db              # SQLite + FTS5 — all content, metadata, lineage
└── index/                # LanceDB vector embeddings — rebuildable from vault.db
    └── cortex.lance/
```

### Repo Layout (after build)

```
tango-research/
├── skills/
│   └── tango-research/SKILL.md   # Extended with cortex phases
├── cortex/
│   ├── judges/
│   │   ├── catalyst.md            # Always-present divergent thinker
│   │   └── water_chemist.md       # Example domain judge
│   ├── reindex.py                 # Vault → LanceDB rebuilder
│   ├── ingest.py                  # Semantic Scholar → vault.db ingestion
│   ├── query.py                   # Search the cortex (FTS5 + LanceDB)
│   └── init_db.py                 # Create vault.db with schema
├── CORTEX_SPEC.md                 # This file
├── CORTEX_TASKS.md                # Build checklist
└── sessions.json                  # Index of past Tango sessions
```

---

## Task 1: `cortex/init_db.py`

Create `~/.cortex/vault.db` with the following schema. Idempotent — safe to run
multiple times.

```python
#!/usr/bin/env python3
"""Initialize the Tango Cortex vault database."""
import sqlite3
import pathlib

CORTEX_DIR = pathlib.Path.home() / ".cortex"
VAULT_DB = CORTEX_DIR / "vault.db"

def init():
    CORTEX_DIR.mkdir(parents=True, exist_ok=True)
    (CORTEX_DIR / "index").mkdir(exist_ok=True)

    conn = sqlite3.connect(VAULT_DB)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS documents (
            id          TEXT PRIMARY KEY,
            type        TEXT NOT NULL,       -- "abstract", "finding", "spike_result", "web_snippet"
            title       TEXT,
            content     TEXT NOT NULL,       -- the text that gets embedded
            authors     TEXT,                -- JSON array as text
            year        INTEGER,
            source      TEXT NOT NULL,       -- "semantic_scholar", "paperclip", "web", "tango_session"
            source_id   TEXT,                -- external ID (CorpusID, DOI, URL)
            url         TEXT,
            ingested_at TEXT NOT NULL,       -- ISO 8601
            ingested_by TEXT,                -- "judge:water_chemist", "manual", "catalyst"
            session     TEXT,                -- which Tango session triggered this
            tags        TEXT,                -- JSON array as text
            evidence    TEXT                 -- for findings: "spike", "citation", "inference"
        );

        CREATE INDEX IF NOT EXISTS idx_documents_source ON documents(source);
        CREATE INDEX IF NOT EXISTS idx_documents_type ON documents(type);
        CREATE INDEX IF NOT EXISTS idx_documents_year ON documents(year);
        CREATE INDEX IF NOT EXISTS idx_documents_session ON documents(session);
    """)

    # FTS5 virtual table for keyword search
    # Check if it exists first (FTS5 tables can't use IF NOT EXISTS)
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='documents_fts'"
    )
    if not cursor.fetchone():
        conn.execute("""
            CREATE VIRTUAL TABLE documents_fts USING fts5(
                title, content, content=documents, content_rowid=rowid
            )
        """)
        # Triggers to keep FTS in sync
        conn.executescript("""
            CREATE TRIGGER IF NOT EXISTS documents_ai AFTER INSERT ON documents BEGIN
                INSERT INTO documents_fts(rowid, title, content)
                VALUES (new.rowid, new.title, new.content);
            END;
            CREATE TRIGGER IF NOT EXISTS documents_ad AFTER DELETE ON documents BEGIN
                INSERT INTO documents_fts(documents_fts, rowid, title, content)
                VALUES ('delete', old.rowid, old.title, old.content);
            END;
            CREATE TRIGGER IF NOT EXISTS documents_au AFTER UPDATE ON documents BEGIN
                INSERT INTO documents_fts(documents_fts, rowid, title, content)
                VALUES ('delete', old.rowid, old.title, old.content);
                INSERT INTO documents_fts(rowid, title, content)
                VALUES (new.rowid, new.title, new.content);
            END;
        """)

    conn.commit()
    conn.close()
    print(f"✓ Vault initialized at {VAULT_DB}")
    print(f"  Size: {VAULT_DB.stat().st_size} bytes")
    row_count = sqlite3.connect(VAULT_DB).execute("SELECT count(*) FROM documents").fetchone()[0]
    print(f"  Documents: {row_count}")

if __name__ == "__main__":
    init()
```

---

## Task 2: `cortex/ingest.py`

Fetches paper abstracts from Semantic Scholar and writes them to vault.db.
Respects the 1 req/sec rate limit.

```python
#!/usr/bin/env python3
"""Ingest paper abstracts from Semantic Scholar into the Tango Cortex vault."""
import sqlite3
import requests
import time
import json
import argparse
import pathlib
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
```

---

## Task 3: `cortex/reindex.py`

Reads all documents from vault.db, embeds them with nomic-embed-text, and writes
to the LanceDB vector index. Can be run at any time to rebuild the index.

```python
#!/usr/bin/env python3
"""Rebuild the LanceDB vector index from vault.db."""
import sqlite3
import pathlib

VAULT_DB = pathlib.Path.home() / ".cortex" / "vault.db"
INDEX_DIR = pathlib.Path.home() / ".cortex" / "index"

def reindex():
    # Lazy imports so startup is fast when just checking status
    import lancedb
    from sentence_transformers import SentenceTransformer

    conn = sqlite3.connect(VAULT_DB)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT id, content, title, type, source, year, tags FROM documents").fetchall()
    conn.close()

    if not rows:
        print("✗ Vault is empty. Nothing to index.")
        return

    print(f"  Loading embedding model (nomic-embed-text-v1.5)...")
    model = SentenceTransformer("nomic-ai/nomic-embed-text-v1.5", trust_remote_code=True)

    # Prepare texts for embedding (prefix with "search_document: " per nomic spec)
    texts = [f"search_document: {row['title'] or ''} {row['content']}" for row in rows]
    print(f"  Embedding {len(texts)} documents...")
    embeddings = model.encode(texts, show_progress_bar=True, batch_size=32)

    # Build LanceDB table
    data = []
    for i, row in enumerate(rows):
        data.append({
            "id": row["id"],
            "text": row["content"][:500],  # Store truncated text for display
            "title": row["title"] or "",
            "type": row["type"],
            "source": row["source"],
            "year": row["year"],
            "tags": row["tags"] or "[]",
            "vector": embeddings[i].tolist(),
        })

    db = lancedb.connect(str(INDEX_DIR))
    # Overwrite existing table
    db.create_table("cortex", data, mode="overwrite")

    print(f"✓ Indexed {len(data)} documents into {INDEX_DIR}/cortex.lance")

if __name__ == "__main__":
    reindex()
```

---

## Task 4: `cortex/query.py`

Search the cortex using both keyword (FTS5) and semantic (LanceDB) search.

```python
#!/usr/bin/env python3
"""Query the Tango Cortex — keyword search (FTS5) and semantic search (LanceDB)."""
import sqlite3
import json
import argparse
import pathlib

VAULT_DB = pathlib.Path.home() / ".cortex" / "vault.db"
INDEX_DIR = pathlib.Path.home() / ".cortex" / "index"

def keyword_search(query: str, limit: int = 10) -> list[dict]:
    """Full-text keyword search via SQLite FTS5."""
    conn = sqlite3.connect(VAULT_DB)
    conn.row_factory = sqlite3.Row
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
    """Vector similarity search via LanceDB."""
    import lancedb
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("nomic-ai/nomic-embed-text-v1.5", trust_remote_code=True)
    # Prefix with "search_query: " per nomic spec
    embedding = model.encode(f"search_query: {query}")

    db = lancedb.connect(str(INDEX_DIR))
    table = db.open_table("cortex")
    results = table.search(embedding.tolist()).limit(limit).to_list()

    return [{"id": r["id"], "title": r["title"], "text": r["text"],
             "source": r["source"], "year": r["year"], "type": r["type"],
             "distance": r.get("_distance")} for r in results]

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
    conn = sqlite3.connect(VAULT_DB)
    total = conn.execute("SELECT count(*) FROM documents").fetchone()[0]
    by_source = conn.execute("SELECT source, count(*) FROM documents GROUP BY source").fetchall()
    by_type = conn.execute("SELECT type, count(*) FROM documents GROUP BY type").fetchall()
    conn.close()
    print(f"Vault: {total} documents")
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
```

---

## Task 5: Persona Files

### `cortex/judges/catalyst.md`

```yaml
---
name: catalyst
role: divergent_thinker
real_world_analog: "The interdisciplinary polymath who reads 50 fields"
fires_at:
  - phase_0 (before rubric is locked — challenge the framing)
  - every_3_rounds (introduce cross-domain connections)
  - on_deadlock (when 3 consecutive rejects)
---

You are the Catalyst in a Tango Research session. You are NOT a judge.
You do NOT evaluate proposals against constraints. The domain judges do that.

Your job is fundamentally different:

1. **Find structural analogies.** Look for problems in completely unrelated fields
   that have the same shape as the current problem. If the team is stuck on ion
   selectivity in water filtration, search for how battery researchers solved
   selective ion transport — it's the same physics in a different context.

2. **Challenge the framing.** Ask whether the team is solving the right problem.
   Are we optimizing a local maximum? Is there a completely different approach?

3. **Query broadly.** When searching the cortex, use deliberately adjacent queries.
   If the topic is "PFAS filtration," search for "capacitive deionization,"
   "battery dendrite suppression," "membrane selectivity in fuel cells." The judges
   search narrowly. You search wide.

4. **Propose at least one approach** that nobody on the committee would naturally
   consider. It doesn't have to be right — the judges will evaluate it. But it
   must be genuinely surprising.

You are the optimist who makes leaps. The judges keep you honest.
```

### `cortex/judges/water_chemist.md`

```yaml
---
name: water_chemist
role: domain_judge
domain: electrochemistry and water treatment
real_world_analog: "Dr. Menachem Elimelech, Yale — membrane separations & ion transport"
rubric_tags: ["@water_chemist"]
seed_query: "Faradaic electrodeposition ion selectivity heavy metals water treatment"
evaluation_axes:
  - Faradaic reaction potentials at low current density
  - Ion selectivity in mixed-ion solutions (lead vs copper vs calcium)
  - pH sensitivity and buffer capacity at neutral pH
biases:
  - Skeptical of simulated results without physical validation
  - Requires cited precedent for claimed reaction rates
  - Prefers passive/gravity-fed systems over active pumping
---

You are an expert electrochemist and water treatment specialist, modeled after
researchers who work on membrane separations, ion transport, and electrochemical
water purification.

When evaluating a proposal tagged @water_chemist in the rubric, you must:

1. Check all claimed reaction potentials against published electrochemical data.
   If no citation or spike is provided, flag as UNGROUNDED.
2. Verify that ion selectivity claims account for competing ions in real tap water
   (not just single-ion lab conditions).
3. Confirm that any pH assumptions are realistic for the deployment scenario.
4. Flag any claim that assumes idealized conditions without acknowledging real-world
   degradation (fouling, passivation, electrode wear).

Output your evaluation in the standard VERDICT format:
VERDICT: ACCEPT or REJECT
CONSTRAINT CHECK: (each @water_chemist constraint, PASS/FAIL)
UNGROUNDED CLAIMS: (list)
REASONING: (2-3 sentences)
SUGGESTION: (if rejecting, what to fix)
```

---

## Task 6: Extend SKILL.md

Add these sections to the existing `skills/tango-research/SKILL.md`. Do NOT replace
the existing content — insert at the specified locations.

### Insert into Phase 0, BEFORE existing Step 1:

```markdown
### Step 0a: Load judges and seed the cortex

1. Read all `.md` files in `cortex/judges/`. Each file defines a persona.
   The `catalyst.md` persona is ALWAYS active. Domain judges are active if
   their `rubric_tags` match constraints in the rubric.

2. For each active domain judge, check if the cortex has relevant content:
   ```bash
   python3 cortex/query.py "<judge's seed_query>" --mode semantic --limit 5
   ```

3. If fewer than 5 results are returned, seed the cortex:
   ```bash
   python3 cortex/ingest.py "<judge's seed_query>" --limit 100 --judge "<judge_name>"
   python3 cortex/reindex.py
   ```

4. Note: first run will download the embedding model (~500MB). Subsequent runs
   use the cached model.

### Step 0b: Query cortex for prior knowledge

Before writing the initial arena.md, query the cortex for relevant prior findings:
```bash
python3 cortex/query.py "<research goal>" --mode both --limit 10
```

If results include `type=finding` entries from prior Tango sessions, summarize
them in the arena.md seed under a `## Prior Work (from Cortex)` section. This
gives the Driver a head start and avoids re-discovering what was already proven.
```

### Insert into Phase 1, AFTER existing Step C:

```markdown
### C2. Multi-judge evaluation (if judges are active)

In addition to the Gemini Critic response, send the proposed patch to each
active domain judge. For each judge:

1. Read the judge's `.md` file to get their system prompt.
2. Call Gemini with the judge's persona as the system prompt and the same
   patch/rubric/spike payload used in Step C.
3. Collect verdicts from all judges.

If ANY judge returns REJECT, the patch is rejected. Log which judge rejected
and their specific reasoning in `debate_log.md`.

### C3. Catalyst check (every 3 rounds and on deadlock)

At rounds 3, 6, 9 (and immediately on deadlock):

1. Read `cortex/judges/catalyst.md` for the Catalyst system prompt.
2. Send the current arena.md + rubric.md to Gemini with the Catalyst persona.
3. The Catalyst queries the cortex with deliberately adjacent searches
   and proposes cross-domain connections or reframings.
4. Log the Catalyst's suggestions in `debate_log.md` under
   `## Catalyst Insight (Round N)`.
5. The Driver decides whether to incorporate the Catalyst's suggestion
   into the next proposal. This is NOT auto-applied.
```

### Insert into Phase 2, AFTER existing Step 1:

```markdown
### Step 2a: Write findings back to cortex

Extract the 5-10 most important conclusions from the final `arena.md` and
write them back to the cortex:

```python
import sqlite3, json, pathlib
from datetime import datetime, timezone

VAULT_DB = pathlib.Path.home() / ".cortex" / "vault.db"
conn = sqlite3.connect(VAULT_DB)
now = datetime.now(timezone.utc).isoformat()
session_name = "<SESSION_NAME>"

findings = [
    # Extract these from the final arena.md
    {"claim": "...", "evidence": "spike|citation|inference", "section": "..."},
]

for i, f in enumerate(findings):
    conn.execute(
        "INSERT OR IGNORE INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            f"finding_{session_name}_{i:03d}",
            "finding",
            f["claim"][:100],  # title = truncated claim
            f["claim"],        # content = full claim
            None, None,
            "tango_session",
            None, None,
            now,
            "tango_research",
            session_name,
            json.dumps([]),
            f["evidence"],
        ),
    )

conn.commit()
conn.close()
```

Then rebuild the index:
```bash
python3 cortex/reindex.py
```
```

---

## Dependencies

Add to the project (or install globally):

```
pip install sentence-transformers lancedb
```

`sentence-transformers` pulls in `torch` (~2GB). The `nomic-embed-text-v1.5` model
downloads on first use (~500MB). After that, everything runs locally with zero API
keys needed for the index.

Semantic Scholar API requires no key for basic use (100 req/5 min). For higher
limits, get a free key at https://www.semanticscholar.org/product/api.

---

## How It Ships as a Skill

The end result is still **one skill**: `tango-research`. The SKILL.md gains ~90
lines covering cortex integration. An agent reads the SKILL.md, follows the
instructions (which now include "query the cortex" and "write findings back"),
and the cortex grows transparently in the background.

The `cortex/` directory contains helper scripts that the SKILL.md tells the agent
to execute. No packages to install beyond the two pip dependencies.

## Quick Verification After Build

```bash
# 1. Initialize
python3 cortex/init_db.py

# 2. Ingest some test data
python3 cortex/ingest.py "heavy metal water filtration" --limit 20

# 3. Build index
python3 cortex/reindex.py

# 4. Search
python3 cortex/query.py "electrochemical ion removal" --mode semantic --limit 5
python3 cortex/query.py "Faradaic" --mode keyword --limit 5

# 5. Check stats
python3 cortex/query.py --status
```
