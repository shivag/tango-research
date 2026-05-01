#!/usr/bin/env python3
"""Fetch Consensus papers via the MCP HTTP endpoint and insert into vault.db.

Reuses the OAuth token Claude Code stores in macOS Keychain
("Claude Code-credentials" → mcpOAuth → "consensus-pro|<id>").

Usage:
    python fetch_consensus.py "PFAS filtration" "TPMS gyroid heat exchanger"
    python fetch_consensus.py --judge water_chemist "PFAS removal mechanisms"

Each query calls Consensus once (returns up to 20 papers); duplicates across
queries are handled by SQLite primary-key uniqueness.
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

_venv_dir = pathlib.Path.home() / ".venv-cortex"
_venv_py = _venv_dir / "bin" / "python3"
if _venv_py.exists() and pathlib.Path(sys.prefix) != _venv_dir:
    os.execv(str(_venv_py), [str(_venv_py)] + sys.argv)

import requests
try:
    import pysqlite3 as sqlite3
except ImportError:
    import sqlite3

VAULT_DB = pathlib.Path.home() / ".cortex" / "vault.db"
MCP_URL = "https://mcp.consensus.app/mcp"
KEYCHAIN_SERVICE = "Claude Code-credentials"
HASH_RE = re.compile(r"/details/([a-f0-9]+)/")


def get_oauth_token():
    """Pull the consensus-pro access token from macOS Keychain."""
    raw = subprocess.check_output(
        ["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"]
    ).decode()
    creds = json.loads(raw)
    mcp = creds.get("mcpOAuth", {})
    consensus_keys = [k for k in mcp if k.startswith("consensus-pro|")]
    if not consensus_keys:
        sys.exit("✗ No consensus-pro OAuth entry in keychain. Run /mcp in Claude Code first.")
    entry = mcp[consensus_keys[0]]
    expires_at = entry.get("expiresAt", 0) / 1000
    if expires_at and expires_at < time.time():
        sys.exit(
            f"✗ Token expired at {datetime.fromtimestamp(expires_at)}. "
            f"Run /mcp in Claude Code to refresh."
        )
    return entry["accessToken"]


def mcp_call(session, token, method, params=None, request_id=None, session_id=None):
    """Single JSON-RPC call to the Consensus MCP endpoint."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    body = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        body["params"] = params
    if request_id is not None:
        body["id"] = request_id
    resp = session.post(MCP_URL, headers=headers, data=json.dumps(body), timeout=60)
    new_session_id = resp.headers.get("Mcp-Session-Id") or session_id
    text = resp.text
    # Server may answer SSE-framed JSON (data: {...}) — strip if present
    if text.startswith("event:") or "\ndata:" in text or text.startswith("data:"):
        for line in text.splitlines():
            if line.startswith("data: "):
                text = line[len("data: "):]
                break
    if request_id is None:
        return None, new_session_id  # notification, no response body
    if not resp.ok:
        sys.exit(f"✗ HTTP {resp.status_code} on {method}: {text[:300]}")
    return json.loads(text), new_session_id


def init_session(session, token):
    """MCP initialize handshake. Returns session ID."""
    init_resp, session_id = mcp_call(
        session, token, "initialize",
        params={
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "tango-cortex-fetch", "version": "0.1"},
        },
        request_id=1,
    )
    if "error" in init_resp:
        sys.exit(f"✗ initialize failed: {init_resp['error']}")
    mcp_call(session, token, "notifications/initialized", session_id=session_id)
    return session_id


def search(session, token, session_id, query, request_id):
    """Call the Consensus search tool."""
    resp, _ = mcp_call(
        session, token, "tools/call",
        params={"name": "search", "arguments": {"query": query}},
        request_id=request_id,
        session_id=session_id,
    )
    if "error" in resp:
        sys.exit(f"✗ search '{query}' failed: {resp['error']}")
    return resp["result"]


def extract_papers(tool_result, query):
    """Pull a list of paper dicts out of the MCP tool response.

    Consensus returns content blocks of type 'text'; the text payload contains
    the structured paper data. Format may evolve — try the structured path
    (structuredContent / annotations) first, fall back to parsing the human-
    readable text.
    """
    structured = tool_result.get("structuredContent")
    if isinstance(structured, dict) and "papers" in structured:
        return _normalize(structured["papers"], query)
    if isinstance(structured, list):
        return _normalize(structured, query)
    # Fallback: regex over text content
    text_blocks = [
        c.get("text", "") for c in tool_result.get("content", []) if c.get("type") == "text"
    ]
    full_text = "\n".join(text_blocks)
    return _parse_text(full_text, query)


def _normalize(items, query):
    out = []
    for it in items:
        url = it.get("url") or it.get("paperUrl") or ""
        m = HASH_RE.search(url)
        if not m:
            continue
        out.append({
            "hash": m.group(1),
            "title": it.get("title", ""),
            "abstract": it.get("abstract") or it.get("summary") or "",
            "authors": it.get("authors") or [],
            "year": it.get("year"),
            "citations": it.get("citationCount") or it.get("citations"),
            "journal": it.get("journal") or it.get("venue") or "",
            "url": url,
            "queries": [query],
        })
    return out


def _parse_text(text, query):
    """Fallback parser for the human-readable [N] format."""
    pattern = re.compile(
        r"\[(\d+)\]\s*\[(.+?)\]\((https://consensus\.app/papers/details/([a-f0-9]+)/[^\)]*)\)"
        r"\s*\(([^,]+?)\s*et al\.\s*,\s*(\d{4}),\s*(\d+)\s*citations,\s*([^\)]+?)\)\n\s*(.+?)(?=\n\n\[|\Z)",
        re.DOTALL,
    )
    out = []
    for m in pattern.finditer(text):
        out.append({
            "hash": m.group(4),
            "title": m.group(2).strip(),
            "abstract": m.group(9).strip(),
            "authors": [m.group(5).strip()],
            "year": int(m.group(6)),
            "citations": int(m.group(7)),
            "journal": m.group(8).strip(),
            "url": m.group(3),
            "queries": [query],
        })
    return out


def insert_papers(papers, judge):
    if not papers:
        return 0, 0
    conn = sqlite3.connect(VAULT_DB)
    now = datetime.now(timezone.utc).isoformat()
    inserted = skipped = 0
    for p in papers:
        if not p.get("abstract", "").strip():
            skipped += 1
            continue
        doc_id = f"consensus_{p['hash']}"
        if conn.execute("SELECT 1 FROM documents WHERE id = ?", (doc_id,)).fetchone():
            skipped += 1
            continue
        tags = [f"query:{q}" for q in p["queries"]]
        if p.get("journal"):
            tags.insert(0, f"journal:{p['journal']}")
        if p.get("citations") is not None:
            tags.insert(1, f"citations:{p['citations']}")
        conn.execute(
            "INSERT INTO documents (id, type, title, content, authors, year, source, source_id, url, ingested_at, ingested_by, session, tags, evidence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                doc_id, "abstract", p["title"], p["abstract"],
                json.dumps(p["authors"]), p.get("year"),
                "consensus", p["hash"], p["url"], now,
                f"judge:{judge}" if judge != "manual" else "manual",
                None, json.dumps(tags), None,
            ),
        )
        inserted += 1
    conn.commit()
    conn.close()
    return inserted, skipped


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("queries", nargs="+", help="One or more search queries")
    ap.add_argument("--judge", default="manual")
    args = ap.parse_args()

    token = get_oauth_token()
    session = requests.Session()
    print("→ Initializing MCP session...")
    session_id = init_session(session, token)
    print(f"  Session: {session_id or '(none)'}")

    total_inserted = 0
    total_skipped = 0
    for i, q in enumerate(args.queries, start=2):
        print(f"\n→ Searching: {q!r}")
        result = search(session, token, session_id, q, request_id=i)
        papers = extract_papers(result, q)
        print(f"  Got {len(papers)} papers")
        ins, skip = insert_papers(papers, args.judge)
        print(f"  Inserted {ins}, skipped {skip}")
        total_inserted += ins
        total_skipped += skip

    print(f"\n✓ Done. Inserted {total_inserted}, skipped {total_skipped} across {len(args.queries)} queries.")
    print(f"  Run reindex.py next to embed the new docs.")


if __name__ == "__main__":
    main()
