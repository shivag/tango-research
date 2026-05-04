---
name: tango-research
description: Adversarial research loop utilizing Test-Driven Development (TDD) for physical and biological sciences. The agent acts as a Driver proposing executable physical/biological models (Spikes). The "Critic" is entirely removed; instead, proposals must pass a Python-based test suite (`test_constraints.py`) defining immutable physical laws and project constraints. Use when the user wants to grind a research question into a defensible artifact backed by executable code.
---

# Tango Research Mode (Spike-First TDD)

You are executing **Tango Research Mode** — an automated TDD framework for engineering and scientific research. You act as the **Driver**. There is no AI Critic. Your proposals are judged solely by whether they pass a suite of executable Python tests (`test_constraints.py`).

**The user's research goal** will be given in their request. If the goal is missing or unclear, ask for it once, then proceed.

---

## Phase 0: Bootstrap

### Step 0a: Load judges and seed the cortex

1. Read all `.md` files in `cortex/judges/`. Each file defines a persona.
   The `catalyst.md` persona is ALWAYS active. Domain judges are active if
   their `rubric_tags` match constraints in the rubric.

2. For each active domain judge, check if the cortex has relevant content:
   ```bash
   python3 ~/.agents/skills/tango-research/scripts/cortex/query.py "<judge's seed_query>" --mode semantic --limit 5
   ```

3. If fewer than 5 results are returned, seed the cortex:
   ```bash
   python3 ~/.agents/skills/tango-research/scripts/cortex/ingest.py "<judge's seed_query>" --limit 100 --judge "<judge_name>"
   python3 ~/.agents/skills/tango-research/scripts/cortex/reindex.py
   ```

### Step 0b: Query cortex for prior knowledge

Before writing the initial arena.md, query the cortex for relevant prior findings:
```bash
python3 ~/.agents/skills/tango-research/scripts/cortex/query.py "<research goal>" --mode both --limit 10
```

If results include `type=finding` entries from prior Tango sessions, summarize
them in the arena.md seed under a `## Prior Work (from Cortex)` section. This
gives the Driver a head start and avoids re-discovering what was already proven.

### Step 1: Create the session workspace

Determine the project root from the current working directory. Create:

```bash
SESSION_NAME="$(date +%Y-%m-%d)_<short-slug-from-goal>"
mkdir -p "tango/$SESSION_NAME/models"
touch "tango/$SESSION_NAME/test_constraints.py"
touch "tango/$SESSION_NAME/arena.md"
```

### Step 2: Research the domain

1. Read ALL relevant files in this project (READMEs, goals docs, existing research, code).
2. Use web search to find 3-5 key papers or benchmarks relevant to the goal.
3. Note key findings for the arena.

### Step 3: Draft `test_constraints.py` (The Executable Rubric)

Write the initial test suite. This script defines the immutable rules of physics, biology, and project constraints.
Use standard Python `assert` statements. This replaces the old markdown `rubric.md`.

```python
#!/usr/bin/env python3
import sys
import os

# Ensure we can import from the models directory
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'models')))

try:
    from proposed_model import calculate_metrics
except ImportError:
    print("FAIL: models/proposed_model.py not found or missing calculate_metrics().")
    sys.exit(1)

def test_constraints():
    print("Running Constraint Tests...")
    metrics = calculate_metrics()
    
    # Define hard constraints (phys, op, mfg) using assert statements
    
    # C1 (op): Economic budget
    assert 'energy_kwh' in metrics, "Model must output 'energy_kwh'"
    assert metrics['energy_kwh'] < 5.0, f"FAIL (op): Energy {metrics['energy_kwh']} exceeds 5.0 kWh limit"
    
    # C2 (phys): Thermodynamics / Mass Balance
    # Example: assert metrics['gibbs_free_energy'] < 0, "FAIL (phys): Reaction must be exergonic"

    print("PASS: All constraints met.")
    
if __name__ == "__main__":
    test_constraints()
```

### Step 4: Seed the arena with an ELI12 summary

Every Tango session's `arena.md` MUST begin with an **ELI12 summary** — a plain-English "explain it like I'm 12" version of where the argument currently stands. At bootstrap, this is 1–2 paragraphs framing the question and noting no arguments exist yet.

Append an **ELI12 Changelog** table at the bottom of `arena.md` with columns: `Version | After Round | What's new since previous | Why it changed`. The initial row is `v0 | bootstrap | Initial ELI12 written. | Session start.`

### Step 5: Git commit + present to user

```bash
git add tango/<SESSION>/
git commit -m "tango: init session '<SESSION>'"
```

**STOP HERE.** Present `test_constraints.py` to the user. Explain each test. Ask if they want changes to the constraints. Do NOT proceed until the user explicitly says to continue.

### Phase 0.5: Deep Research Seed

Now that the tests are locked, run a targeted Gemini Deep Research pass using the constraints file.

```bash
# Run the deep research script and seed the vault
python3 ~/.agents/skills/tango-research/scripts/cortex/deep_research.py --rubric "tango/<SESSION>/test_constraints.py" --session <SESSION>

# Rebuild the vector index with the new findings
python3 ~/.agents/skills/tango-research/scripts/cortex/reindex.py
```

The Driver must review these targeted findings (from `vault.db` or via `cortex/query.py`) to formulate the first model in Phase 1.

---

## Phase 1: Tango Loop (TDD Loop)

For each round:

### A. Driver (you) proposes a physical/biological model

1. Read `test_constraints.py` and `arena.md`.
2. Check `cortex/spike_registry/` (recursively) to see if there are any pre-existing verified math/physics functions you can reuse.
3. Write or update a python script at `tango/<SESSION>/models/proposed_model.py` that implements your proposed physical mechanism or biological pathway. It MUST implement the `calculate_metrics()` function expected by the test suite.

### B. Execute the Tests

Run the test suite:
```bash
python3 "tango/<SESSION>/test_constraints.py"
```

### C. Process Verdict

- **PASS:** The model works! 
  1. Apply your findings to `arena.md`. Rewrite the ELI12 summary at the top to reflect the new state, and add a row to the ELI12 Changelog describing the physical breakthrough.
  2. The loop is complete. Go to Phase 2.
- **FAIL:** The script will print an `AssertionError` traceback. 
  1. Read the traceback. It tells you exactly which physical/biological law or operational constraint you broke.
  2. Do not touch `arena.md`'s successful findings section. 
  3. Start a new round. Update `models/proposed_model.py` to fix the physics.
  4. If you mathematically prove that the constraints make the entire approach impossible, declare a **FATAL FLAW** in `arena.md` and STOP the loop. Do not keep guessing parameters if the physics are fundamentally broken.

### D. Catalyst Mode (Deadlock)

If you FAIL 3 times in a row, you are deadlocked. You must act as the **Catalyst**.
Write a **Mutant Spike**: a radically different model in `models/proposed_model.py` that attempts to pass the failing test from a completely orthogonal angle (e.g., swapping a mechanical filtration model for an electrostatic one, or a bacterial model for a fungal one). Look at the `cortex/judges/catalyst.md` persona for inspiration.

### E. Git commit

After each round (whether PASS or FAIL):
```bash
git add tango/<SESSION>/
git commit -m "tango: round N - <summary of model attempt>"
```

---

## Phase 2: Converge

When constraints are passed OR a fatal flaw is definitively proven:

### Step 2a: Write findings back to cortex

Extract the 5-10 most important conclusions from the final `arena.md` and write them back to the cortex.
When logging a `fatal_flaw` or `immutable_principle`, you MUST include the quantitative metric and the script that proved it.

```python
import sqlite3, json, pathlib
from datetime import datetime, timezone

VAULT_DB = pathlib.Path.home() / ".cortex" / "vault.db"
conn = sqlite3.connect(VAULT_DB)
now = datetime.now(timezone.utc).isoformat()
session_name = "<SESSION_NAME>"

findings = [
    # Format: PRINCIPLE: <domain>/<specific_metric> <operator> <value> | SOURCE: <script_name>
    {"claim": "PRINCIPLE: pfas/atomization_energy >= 5.8 kWh/1000gal @ 100GPM | SOURCE: proposed_model.py", "evidence": "proposed_model.py", "section": "Fatal Flaw"},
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
python3 ~/.agents/skills/tango-research/scripts/cortex/reindex.py
```

### Step 2b: Save verified models to Spike Registry

If the session resulted in a PASS, copy the successful `models/proposed_model.py` into `cortex/spike_registry/<domain>/<descriptive_name>.py` so future sessions can import and reuse the verified math.

```bash
mkdir -p cortex/spike_registry/<domain>
cp tango/<SESSION>/models/proposed_model.py cortex/spike_registry/<domain>/<descriptive_name>.py
```

### Step 2c: Git commit and push
```bash
git add tango/<SESSION>/ cortex/spike_registry/
git commit -m "tango: session '<SESSION>' complete"
git push
```
Tell the user their deliverables: `arena.md` (research doc), `test_constraints.py` (immutable rules), and `models/` (executable proof).
