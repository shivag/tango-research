# Tango Cortex: Build Checklist

Hand this to Claude Code alongside `CORTEX_SPEC.md`. Check items off as you go.

## Phase 1: Foundation

- [ ] `cortex/init_db.py` — Create `~/.cortex/vault.db` with schema + FTS5
  - Run it and verify: `python3 cortex/init_db.py`
- [ ] `cortex/ingest.py` — Semantic Scholar → vault.db ingestion
  - Test: `python3 cortex/ingest.py "heavy metal water filtration" --limit 20`
  - Verify: `sqlite3 ~/.cortex/vault.db "SELECT count(*) FROM documents"`
- [ ] `cortex/reindex.py` — vault.db → LanceDB vector index
  - First run downloads nomic-embed-text (~500MB)
  - Test: `python3 cortex/reindex.py`
- [ ] `cortex/query.py` — Search (keyword + semantic + status)
  - Test keyword: `python3 cortex/query.py "Faradaic" --mode keyword`
  - Test semantic: `python3 cortex/query.py "electrochemical ion removal" --mode semantic`
  - Test status: `python3 cortex/query.py --status`

## Phase 2: Personas

- [ ] `cortex/judges/catalyst.md` — The Catalyst persona (always present)
- [ ] `cortex/judges/water_chemist.md` — Example domain judge

## Phase 3: SKILL.md Integration

- [ ] Add Step 0a to Phase 0 — Load judges, seed cortex if thin
- [ ] Add Step 0b to Phase 0 — Query cortex for prior knowledge, inject into arena seed
- [ ] Add Step C2 to Phase 1 — Multi-judge parallel evaluation
- [ ] Add Step C3 to Phase 1 — Catalyst fires every 3 rounds and on deadlock
- [ ] Add Step 2a to Phase 2 — Distill findings → vault.db → reindex

## Phase 4: Validation

- [ ] Run full end-to-end: `python3 cortex/init_db.py && python3 cortex/ingest.py "PFAS filtration" --limit 50 && python3 cortex/reindex.py && python3 cortex/query.py "PFAS removal" --status`
- [ ] Run a real Tango session using the extended SKILL.md
- [ ] After session: verify findings were written back to vault.db
- [ ] Git commit all changes

## Dependencies

```bash
pip install sentence-transformers lancedb
```

## Notes

- `sentence-transformers` pulls in PyTorch (~2GB). One-time install.
- Semantic Scholar API: no key needed for basic use. 1 req/sec rate limit.
- The embedding model (`nomic-embed-text-v1.5`) downloads on first `reindex.py` run (~500MB). Cached after.
- All code in `CORTEX_SPEC.md` is the reference implementation. Copy it into the actual files.
