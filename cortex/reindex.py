#!/usr/bin/env python3
"""Rebuild the sqlite-vec index from vault.db."""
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
