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

2. **`vec_documents` virtual table inside `vault.db`** — A `sqlite-vec` vector index
   over the same documents. Rebuildable at any time via `cortex/reindex.py`.
   Disposable; lives in the same SQLite file so storage stays unified.

3. **`cortex/judges/*.md`** — Persona definition files (YAML frontmatter + system prompt)
   that define domain experts and the Catalyst. These are committed to git.

4. **Extensions to SKILL.md** — New steps in Phase 0 (seed cortex, query it) and
   Phase 2 (write findings back) of the existing tango-research skill.

### Storage Layout

```
~/.cortex/
└── vault.db   # SQLite — documents table + FTS5 vtable + vec0 vtable
```

All Python deps live in a dedicated venv at `~/.venv-cortex` so they don't
contaminate the user's site-packages. Each `cortex/*.py` script begins with a
re-exec block that auto-switches into that venv if it exists, so a generic
`python3 cortex/foo.py` invocation Just Works.

### Repo Layout (after build)

```
tango-research/
├── skills/
│   └── tango-research/SKILL.md   # Extended with cortex phases
├── cortex/
│   ├── judges/
│   │   ├── catalyst.md            # Always-present divergent thinker
│   │   └── water_chemist.md       # Example domain judge
│   ├── reindex.py                 # Vault → vec_documents rebuilder (sqlite-vec)
│   ├── ingest.py                  # Semantic Scholar → vault.db ingestion
│   ├── query.py                   # Search the cortex (FTS5 + sqlite-vec)
│   ├── deep_research.py           # Gemini Deep Research pass and vault seeder
│   └── init_db.py                 # Create vault.db with schema
├── CORTEX_SPEC.md                 # This file
├── CORTEX_TASKS.md                # Build checklist
└── sessions.json                  # Index of past Tango sessions
```

---

## Task 1: `cortex/init_db.py`

Create `~/.cortex/vault.db` with the following schema. Idempotent — safe to run
multiple times. Defines three tables: `documents` (canonical store), an FTS5
shadow for keyword search, and a `vec0` virtual table for vector search.

```python
#!/usr/bin/env python3
"""Initialize the Tango Cortex vault database."""
import os, sys, pathlib

_venv_dir = pathlib.Path.home() / ".venv-cortex"
_venv_py = _venv_dir / "bin" / "python3"
if _venv_py.exists() and pathlib.Path(sys.prefix) != _venv_dir:
    os.execv(str(_venv_py), [str(_venv_py)] + sys.argv)

try:
    import pysqlite3 as sqlite3  # macOS stdlib sqlite3 lacks extension loading
except ImportError:
    import sqlite3
import sqlite_vec

CORTEX_DIR = pathlib.Path.home() / ".cortex"
VAULT_DB = CORTEX_DIR / "vault.db"
EMBED_DIM = 768  # nomic-embed-text-v1.5

def init():
    CORTEX_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(VAULT_DB)
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)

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

    # FTS5 virtual table — created once (FTS5 doesn't support IF NOT EXISTS)
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='documents_fts'"
    )
    if not cursor.fetchone():
        conn.execute("""
            CREATE VIRTUAL TABLE documents_fts USING fts5(
                title, content, content=documents, content_rowid=rowid
            )
        """)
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

    # vec0 virtual table for vector search — also doesn't support IF NOT EXISTS
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='vec_documents'"
    )
    if not cursor.fetchone():
        conn.execute(f"""
            CREATE VIRTUAL TABLE vec_documents USING vec0(
                embedding FLOAT[{EMBED_DIM}]
            )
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

Reads all documents from vault.db, embeds them with nomic-embed-text, and
writes them into the `vec_documents` virtual table (sqlite-vec). Can be run at
any time to rebuild the index — it `DELETE`s `vec_documents` first, so it's a
full rebuild.

```python
#!/usr/bin/env python3
"""Rebuild the sqlite-vec index from vault.db."""
import os, sys, pathlib

_venv_dir = pathlib.Path.home() / ".venv-cortex"
_venv_py = _venv_dir / "bin" / "python3"
if _venv_py.exists() and pathlib.Path(sys.prefix) != _venv_dir:
    os.execv(str(_venv_py), [str(_venv_py)] + sys.argv)

try:
    import pysqlite3 as sqlite3
except ImportError:
    import sqlite3
import sqlite_vec

VAULT_DB = pathlib.Path.home() / ".cortex" / "vault.db"

def reindex():
    from sentence_transformers import SentenceTransformer

    conn = sqlite3.connect(VAULT_DB)
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        "SELECT rowid, id, content, title FROM documents"
    ).fetchall()

    if not rows:
        print("✗ Vault is empty. Nothing to index.")
        conn.close()
        return

    print(f"  Loading embedding model (nomic-embed-text-v1.5)...")
    model = SentenceTransformer("nomic-ai/nomic-embed-text-v1.5", trust_remote_code=True)

    # Prefix per nomic spec
    texts = [f"search_document: {row['title'] or ''} {row['content']}" for row in rows]
    print(f"  Embedding {len(texts)} documents...")
    embeddings = model.encode(texts, show_progress_bar=True, batch_size=32)

    # Replace all vectors — full rebuild
    conn.execute("DELETE FROM vec_documents")
    for row, emb in zip(rows, embeddings):
        conn.execute(
            "INSERT INTO vec_documents(rowid, embedding) VALUES (?, ?)",
            (row["rowid"], sqlite_vec.serialize_float32(emb.tolist())),
        )
    conn.commit()
    conn.close()

    print(f"✓ Indexed {len(rows)} documents into vec_documents (vault.db)")

if __name__ == "__main__":
    reindex()
```

---

## Task 4: `cortex/query.py`

Search the cortex using both keyword (FTS5) and semantic (sqlite-vec) search.

```python
#!/usr/bin/env python3
"""Query the Tango Cortex — keyword search (FTS5) and semantic search (sqlite-vec)."""
import os, sys, pathlib

_venv_dir = pathlib.Path.home() / ".venv-cortex"
_venv_py = _venv_dir / "bin" / "python3"
if _venv_py.exists() and pathlib.Path(sys.prefix) != _venv_dir:
    os.execv(str(_venv_py), [str(_venv_py)] + sys.argv)

try:
    import pysqlite3 as sqlite3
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
```

---

## Task 4b: `cortex/deep_research.py`

Execute a Gemini Deep Research pass using the locked rubric constraints, and seed vault.db with the findings.

```python
#!/usr/bin/env python3
"""Execute a Gemini Deep Research pass using the rubric constraints, and seed vault.db."""

import os
import sys
import pathlib

# Re-exec into the cortex venv if it exists
_venv_py = pathlib.Path.home() / ".venv-cortex" / "bin" / "python3"
if _venv_py.exists() and pathlib.Path(sys.executable).resolve() != _venv_py.resolve():
    os.execv(str(_venv_py), [str(_venv_py)] + sys.argv)

import json
import sqlite3
import argparse
from datetime import datetime, timezone
try:
    from google import genai
    from google.genai import types
except ImportError:
    print("google-genai not installed. Please run:")
    print("~/.venv-cortex/bin/pip install google-genai pydantic")
    sys.exit(1)
from pydantic import BaseModel, Field

VAULT_DB = pathlib.Path.home() / ".cortex" / "vault.db"

class Finding(BaseModel):
    claim: str = Field(description="A specific, actionable technical claim or capability found in research.")
    evidence: str = Field(description="The source, URL, or citation backing this claim.")
    relevance: str = Field(description="How this specifically addresses one of the rubric constraints.")

class ResearchReport(BaseModel):
    findings: list[Finding]

def get_api_key():
    """Fallback logic matching SKILL.md for API keys."""
    for env_path in ["~/.agents/tango.env", "~/.agents/.env"]:
        path = pathlib.Path(env_path).expanduser()
        if path.exists():
            with open(path) as f:
                for line in f:
                    if line.startswith("GEMINI_API_KEY="):
                        return line.split("=", 1)[1].strip().strip('"\\'')
    return os.environ.get("GEMINI_API_KEY")

def run_deep_research(rubric_path: str, session: str, depth_minutes: int):
    rubric_file = pathlib.Path(rubric_path)
    if not rubric_file.exists():
        print(f"✗ Rubric not found: {rubric_file}")
        sys.exit(1)
        
    rubric_text = rubric_file.read_text()
    api_key = get_api_key()
    if not api_key:
        print("✗ GEMINI_API_KEY not found in ~/.agents/tango.env or environment.")
        sys.exit(1)

    print(f"  Starting Gemini Deep Research pass (Search Enabled)...")
    print(f"  Target Session: {session}")
    print(f"  Constraints loaded from: {rubric_file.name}")

    client = genai.Client(api_key=api_key)
    
    prompt = f"""
You are an expert engineering researcher. You have been given a strict rubric containing immutable constraints and goals for a new engineering design project.

Your task is to conduct a deep web search (using the Google Search tool) to find the absolute state-of-the-art approaches, materials, or methodologies that fit WITHIN these exact constraints.
Do not return generic solutions that violate the constraints (e.g., do not suggest $1000 solutions if the budget constraint is $20).

RUBRIC:
{{rubric_text}}

Output 5 to 10 highly specific technical findings. For each finding, provide the exact claim, the evidence/URL you found via search, and which specific rubric constraint it addresses.
"""

    print("  Querying Gemini (this may take a few minutes as it searches the web)...")
    response = client.models.generate_content(
        model='gemini-2.5-pro',
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[{"google_search": {}}],
            response_mime_type="application/json",
            response_schema=ResearchReport,
            temperature=0.2
        ),
    )

    try:
        report = json.loads(response.text)
    except Exception as e:
        print(f"✗ Failed to parse Gemini response: {e}")
        sys.exit(1)

    findings = report.get("findings", [])
    if not findings:
        print("✗ No findings returned.")
        return

    print(f"✓ Found {len(findings)} targeted technical approaches.")
    
    # Save to vault
    conn = sqlite3.connect(VAULT_DB)
    now = datetime.now(timezone.utc).isoformat()
    inserted = 0

    for i, f in enumerate(findings):
        # Truncate title
        title = f["claim"][:100] + "..." if len(f["claim"]) > 100 else f["claim"]
        content = f"{f['claim']}\\n\\nRelevance: {f['relevance']}"
        
        doc_id = f"finding_dr_{session}_{now.replace(':','').replace('-','')}_{i}"
        
        try:
            conn.execute(
                "INSERT INTO documents (id, type, title, content, authors, year, source, source_id, url, ingested_at, ingested_by, session, tags, evidence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    doc_id,
                    "finding",
                    title,
                    content,
                    None, None,
                    "gemini_deep_research",
                    None,
                    f["evidence"][:200], # store url/evidence here
                    now,
                    "gemini_agent",
                    session,
                    json.dumps([]),
                    f["evidence"]
                ),
            )
            inserted += 1
        except Exception as e:
            print(f"  Warning: failed to insert finding: {e}")

    conn.commit()
    conn.close()
    print(f"✓ Wrote {inserted} findings to vault.db")
    print("  Run 'python3 cortex/reindex.py' to update the vector index.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run a Deep Research pass against a rubric constraints.")
    parser.add_argument("--rubric", required=True, help="Path to the rubric.md file")
    parser.add_argument("--session", required=True, help="Tango session name")
    parser.add_argument("--depth", type=int, default=10, help="Depth/Time limit proxy (not currently used directly by SDK but reserved for future).")
    args = parser.parse_args()
    
    run_deep_research(args.rubric, args.session, args.depth)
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

Install into a dedicated venv so the user's site-packages stay clean:

```bash
python3 -m venv ~/.venv-cortex
~/.venv-cortex/bin/pip install --upgrade pip
~/.venv-cortex/bin/pip install sentence-transformers sqlite-vec requests pysqlite3 einops
```

Each `cortex/*.py` script auto-execs into `~/.venv-cortex/bin/python3` if the
venv exists, so a generic `python3 cortex/foo.py` invocation lands in the right
interpreter. `pysqlite3` is required on macOS because the system Python's
`sqlite3` is built without `--enable-loadable-sqlite-extensions`, which
`sqlite-vec` needs. `einops` is needed by the nomic-embed-text-v1.5 model code
(loaded via `trust_remote_code=True`) and isn't pulled in transitively.

`sentence-transformers` pulls in `torch` (~2GB) inside the venv. The
`nomic-embed-text-v1.5` model downloads on first use (~500MB) into the
HuggingFace cache. After that, everything runs locally with zero API keys
needed for the index.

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

---

## Task 7: `tango-res-team` Components

`tango-res-team` is a meta-skill that acts as the Principal Investigator. It employs a **10-to-3 Automated Triage Funnel**. First, it brainstorms 10 divergent technical directions and uses a zero-shot LLM heuristic check to instantly prune ideas that violate basic physics or kinetics. It curates the Top 3 surviving ideas. Then, it orchestrates 3 serial `tango-research` deep loops on those survivors, aggregates findings, ranks the ideas, updates a persistent Top-K Leaderboard, and produces an Executive Summary.

### `cortex/res_team_orchestrator.py`

This script provides the execution engine for the PI.

```bash
# Seed a new session (creates 10 theses, triages, and sets up dirs for top 3)
python3 cortex/res_team_orchestrator.py seed "Lead pipes"
# Or run in auto-seeding mode to pull from the Top-K Leaderboard
python3 cortex/res_team_orchestrator.py seed auto

# Synthesize results after the serial sprints
python3 cortex/res_team_orchestrator.py synthesize --session_dir tango/2026-05-02_lead_pipes
```

### `skills/tango-res-team/SKILL.md`

A distinct skill file that defines the PI workflow. It instructs the agent to run the `res_team_orchestrator.py` seed (which handles the automated triage), run the modified `tango-research` deep loop serially 3 times on the survivors (while compounding failure modes), and then synthesize.
