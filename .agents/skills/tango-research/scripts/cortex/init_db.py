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
