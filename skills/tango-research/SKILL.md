---
name: tango-research
description: Adversarial research loop inspired by Karpathy's Autoresearch. The agent acts as Driver proposing improvements to a research document; Gemini acts as Critic evaluating every proposal via API; every quantitative claim is verified by an executable Python "spike." Use when the user wants to grind a research question, design problem, or technical argument into a defensible artifact (arena.md) backed by runnable evidence, rather than accepting the first plausible answer. Particularly suited to projects where vague claims ("efficient," "good enough") need to be converted into binary pass/fail criteria.
---

# Tango Research Mode

You are executing **Tango Research Mode** — an adversarial brainstorming framework inspired by Karpathy's Autoresearch loop. You act as the **Driver** proposing improvements to a research document. Gemini acts as the **Critic** evaluating them via API. All claims involving math or physics must be verified by executable **Spike** scripts.

**The user's research goal** will be given in their request (for example, "design a passive pressure regulator for a 3-inch PVC stack"). If the goal is missing or unclear, ask for it once, then proceed.

---

## Phase 0: Bootstrap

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

### Step 1: Create the session workspace

Determine the project root from the current working directory. Create:

```bash
SESSION_NAME="$(date +%Y-%m-%d)_<short-slug-from-goal>"
mkdir -p "tango/$SESSION_NAME/spikes"
touch "tango/$SESSION_NAME/rubric.md"
touch "tango/$SESSION_NAME/arena.md"
touch "tango/$SESSION_NAME/debate_log.md"
```

### Step 2: Research the domain

1. Read ALL relevant files in this project (READMEs, goals docs, existing research, code).
2. Use web search to find 3-5 key papers or benchmarks relevant to the goal.
3. Note key findings for the arena.

### Step 3: Draft `rubric.md`

Write the initial rubric with this exact structure:

```markdown
# 🔒 Immutable Constraints
*Binary rules. Any proposal violating these is instantly rejected.
Every sub-item is tagged with its floor kind.*

- **C1.1 (op: <product-choice>)** <constraint> — <short justification>
- **C2.1 (mfg: <named vendor/process>)** <constraint> — <short justification>
- **C4.1 (phys)** <constraint> — <short justification>
- **C2.5 (inherent)** <constraint> — <short justification>

# 🎯 Current Active Rubric (Level 1)
*Binary pass/fail. Every item must be verifiable.*
- [ ] <specific, measurable, falsifiable goal>

# ✅ Done Criteria
- All current rubric items pass AND user approves final arena.md.

---
## 🏁 Defeated Rubrics
*(empty)*
```

Rules:
- Every rubric item must be **binary** (pass/fail) and **verifiable** (by spike or citation). No 0-10 scales. No vague words like "good" or "efficient."
- Every **constraint sub-item** must carry one of four floor tags:
  - **`(phys)`** — derived from conservation / thermodynamics / topology. Never relaxable. (e.g. `(phys)` water electrolysis at 1.23 V.)
  - **`(mfg: <vendor>)`** — manufacturing state-of-the-art for the named vendor/process. Relaxable only by citing an alternative vendor. (e.g. `(mfg: JLC3DP SLM 316L)` 0.8 mm min feature.)
  - **`(op: <deployment-choice>)`** — set by deployment envelope. Relaxable only by flagging the product-level change. (e.g. `(op: 3″ Sch 40 PVC)` OD ≤ 77 mm.)
  - **`(inherent)`** — baked into the architecture premise. Relaxing = redesigning the product. (e.g. `(inherent)` identical STL per puck for polarity reversal.)

The tag is load-bearing for the constraint audit in Phase 1 Step H — without it, the audit can't distinguish a hard wall from a soft choice.

### Step 4: Send rubric to Gemini for attack

**API key loading.** The user stores secrets in `~/.agents/` as `KEY=value` lines. Always check **`~/.agents/tango.env` first** (preferred — scopes cleanly with [skills-watch](https://github.com/shivag/skills-watch) or any other runtime guard you use, so only Tango-family skills can read the Tango Gemini key), then fall back to **`~/.agents/.env`** (legacy shared-wallet location for users who haven't split yet). Load `GEMINI_API_TANGO_KEY` first, fall back to `GEMINI_API_KEY`, then the process env. Do NOT trust a key already in `os.environ` unless it matches a file value — placeholder values like `your-key` are common.

Then write and execute this Python script:

```python
#!/usr/bin/env python3
import os, sys, pathlib
from google import genai

def load_key():
    # Preferred: ~/.agents/tango.env (scopes with skills-watch / per-skill allow-lists).
    # Fallback: ~/.agents/.env (legacy shared-wallet location).
    env_files = [
        pathlib.Path.home() / ".agents" / "tango.env",
        pathlib.Path.home() / ".agents" / ".env",
    ]
    file_vals = {}
    for env_file in env_files:
        if env_file.exists():
            for line in env_file.read_text().splitlines():
                line = line.strip()
                for name in ("GEMINI_API_TANGO_KEY", "GEMINI_API_KEY"):
                    if line.startswith(f"{name}=") and name not in file_vals:
                        file_vals[name] = line.split("=", 1)[1].strip().strip('"').strip("'")
    return (file_vals.get("GEMINI_API_TANGO_KEY")
            or file_vals.get("GEMINI_API_KEY")
            or os.environ.get("GEMINI_API_TANGO_KEY")
            or os.environ.get("GEMINI_API_KEY"))

api_key = load_key()
if not api_key or api_key in ("your-key", ""):
    print("ERROR: GEMINI_API_TANGO_KEY / GEMINI_API_KEY not found in ~/.agents/tango.env, ~/.agents/.env, or environment"); sys.exit(1)

client = genai.Client(api_key=api_key)

rubric = open("tango/<SESSION>/rubric.md").read()

# Read all project context files (goals, READMEs, etc.)
project_context = ""
for f in [<list of relevant project files you found in Step 2>]:
    if os.path.exists(f):
        project_context += f"\n\n--- {f} ---\n" + open(f).read()

response = client.models.generate_content(
    model="gemini-2.5-pro",
    contents=f"""You are the CRITIC in a Tango Research session. ATTACK this rubric for vagueness, unmeasurability, or missing constraints.

PROJECT CONTEXT:
{project_context}

PROPOSED RUBRIC:
{rubric}

Tasks:
1. Find any constraint that is vague or unmeasurable. Propose a quantified replacement.
2. Find MISSING constraints the project obviously needs.
3. Find any rubric item that is too easy and propose a harder version.
4. Output your COMPLETE revised rubric in the exact same markdown format.

Be ruthless. Every vague word you let through will cause hallucinated results later."""
)
print(response.text)
```

### Step 5: Integrate Gemini's feedback

Revise `rubric.md` with valid critiques. Note disagreements in `debate_log.md`. Repeat the Gemini call once more (2 total rounds of rubric debate).

### Step 6: Seed the arena with an ELI12 summary

Every Tango session's `arena.md` MUST begin with an **ELI12 summary** — a plain-English "explain it like I'm 12" version of where the argument currently stands. At bootstrap, this is 1–2 paragraphs framing the question and noting no arguments exist yet.

Append an **ELI12 Changelog** table at the bottom of `arena.md` with columns: `Version | After Round | What's new since previous | Why it changed`. The initial row is `v0 | bootstrap | Initial ELI12 written. | Session start.`

In Phase 1 (the Tango loop), every ACCEPT verdict triggers a mandatory ELI12 update: rewrite the top summary to reflect the new state, add a new changelog row describing the delta in user-facing language (not technical). This keeps the argument's current shape readable at a glance even when `arena.md` grows to many sections.

### Step 7: Git commit + present to user

```bash
git add tango/<SESSION>/
git commit -m "tango: init session '<SESSION>'"
```

**STOP HERE.** Present the rubric to the user. Explain each item. Ask if they want changes. Do NOT proceed until the user explicitly says to continue.

After approval:
```bash
git add tango/<SESSION>/rubric.md
git commit -m "tango: rubric approved (level 1)"
git push
```

### Phase 0.5: Deep Research Seed

Now that the constraints are locked, run a targeted Gemini Deep Research pass. This prevents generic hallucinations by feeding the strict rubric bounds directly into the search agent.

```bash
# Run the deep research script and seed the vault
python3 cortex/deep_research.py --rubric tango/<SESSION>/rubric.md --session <SESSION>

# Rebuild the vector index with the new findings
python3 cortex/reindex.py
```

The Driver must review these targeted findings (from `vault.db` or via `cortex/query.py`) to formulate the first patch in Phase 1.

---

## Phase 1: Tango Loop (max 10 rounds)

For each round:

### A. Driver (you) proposes a patch

1. Read `rubric.md`, `arena.md`, `debate_log.md`.
2. Find the weakest section in `arena.md` relative to the rubric.
3. Write your proposed change targeting a specific `##` section.
4. If the proposal has a quantitative claim, write a Spike (Step B).

### B. Spike (if needed)

Create `spikes/spike_NNN_description.py` — a self-contained script that prints results to stdout. Execute with 60s timeout:

```bash
timeout 60 python3 "tango/<SESSION>/spikes/spike_NNN_desc.py" > "tango/<SESSION>/spikes/spike_NNN_output.txt" 2>&1
```

### C. Send to Gemini for critique

Execute a Python script that sends the rubric, arena, debate log, your proposed patch, and any spike output to Gemini with this prompt:

```
You are the CRITIC in a Tango Research session.

RUBRIC: {rubric}
CURRENT ARENA: {arena}
DEBATE LOG: {debate_log}
PROPOSED PATCH: {patch}
SPIKE OUTPUT: {spike_output}

Tasks:
1. Check patch against every 🔒 Immutable Constraint. Violation → REJECT.
2. Check against every 🎯 Active Rubric item. State PASS or FAIL with reason.
3. Flag any UNGROUNDED claims (no spike, no citation).

Output format:
VERDICT: ACCEPT or REJECT
CONSTRAINT CHECK: (each constraint, PASS/FAIL)
RUBRIC CHECK: (each item, PASS/FAIL)
UNGROUNDED CLAIMS: (list)
REASONING: (2-3 sentences)
SUGGESTION: (if rejecting, what to change)

If ALL items PASS:
RUBRIC EVOLUTION: (propose harder Level N+1 items)
```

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

### D. Process verdict

- **ACCEPT:** Apply patch to `arena.md`. **Also rewrite the ELI12 summary at the top to reflect the new state, and add a row to the ELI12 Changelog** describing the user-facing delta (what a 12-year-old would notice changed — NOT the equation or parameter name). Update `debate_log.md`.
- **REJECT:** Don't touch `arena.md` or the ELI12. Log rejection in `debate_log.md`. Increment reject counter.

### E. Deadlock check

3 consecutive rejects on the same item → **run the constraint audit (Step H) immediately**, then STOP and present to the user: "DEADLOCK on [item]. Constraint audit says [constraint] has a physics/manufacturing floor of X; current rubric value is Y. Relaxing to X would [impact]. Which should we relax?" — don't just ask "which should we relax?" blindly. Give the user a grounded relaxation option.

### F. Rubric evolution

If Gemini says all items pass and proposes Level N+1:
1. Move current items to `🏁 Defeated Rubrics`.
2. Write new items to `🎯 Current Active Rubric`.
3. **STOP.** Show user the proposed new level for approval.

### G. Git commit

```bash
git add tango/<SESSION>/
git commit -m "tango: round N - <summary>"
```

### H. Constraint audit — prevent over-constraint

**Triggers (any one fires):** every 3 rounds (3, 6, 9), any REJECT verdict, any R-item FAIL, or user request ("run a constraint audit" / "are we over-constrained?").

**How it works — filter by tag:**

1. **Skip** every `(phys)` and `(inherent)` constraint. These are hard walls by definition.
2. **For each `(mfg: <vendor>)` tagged constraint** that is BINDING (current design sits at the limit) or NEAR (within 1.5×): ask Gemini to name an alternative vendor/process with a looser floor, and quantify the design-space impact.
3. **For each `(op: <product-choice>)` tagged constraint** that is BINDING or NEAR: ask Gemini what product-level change would relax it (bigger housing, booster pump, different inlet spec) and quantify the impact.

**Gemini prompt (short):**
```
For each of these tagged constraints, the design is BINDING or NEAR the limit.

  [paste the subset of (mfg: X) and (op: Y) sub-items from rubric.md
   alongside the spike-measured design values that bump against them]

For each:
  - mfg tags: name one alternative vendor/process with a published looser floor, OR say "no known alternative".
  - op tags: name one product-level change that relaxes it, OR say "not relaxable without redefining product".
  - Quantify the design-space impact: which R-item metric moves, by how much, and whether a verdict flips.

If any relaxation would flip an R-item verdict (FAIL → PASS, or PASS → FAIL), prefix with 🚨.
Output: one row per relaxable sub-item, then a prose summary of the 🚨 flags.
```

**Save output to:** `constraint_audit_rN.md` alongside `arena.md`.

**STOP the loop and present to the user** if any 🚨 flag appears. Frame as:

> "C_x.y is currently Y, tagged (mfg/op: Z). Relaxing to <new value> via <alternative> would flip R_k from FAIL → PASS (metric: X vs threshold T). Do you want to relax?"

**Commit:** `git add constraint_audit_rN.md && git commit -m "tango: constraint audit round N"`.

---

## Phase 2: Converge

When done criteria met or 10 rounds exhausted:

1. Add `## Final Summary` to `debate_log.md` (rounds, levels achieved, key decisions, spikes).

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

2. Git commit and push:
```bash
git add tango/<SESSION>/
git commit -m "tango: session '<SESSION>' complete"
git push
```
3. Tell the user their deliverables: `arena.md` (research doc), `rubric.md` (thinking evolution), `spikes/` (proof), `debate_log.md` (history).
