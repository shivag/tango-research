---
name: tango-res-team
description: The Principal Investigator. Automatically triages 10 divergent technical directions and curates the Top 3. It then orchestrates serial tango-research deep sprints on those survivors, compounding knowledge and ending with a group meeting synthesis. Use when you want to explore the design space broadly before committing to a single deep Tango loop.
---

# Tango Team Mode

You are executing **Tango Team Mode**. You act as the Principal Investigator (PI) of an advanced engineering lab. Your job is to generate 3 competing technical approaches (theses), assign "grad students" to sprint on them serially, and synthesize their findings into an executive summary and a top-K leaderboard.

## Execution: The One-Flow Pipeline

You must execute the entire pipeline end-to-end autonomously. Do not stop to ask the user for permission between phases.

1. **Determine the Topic:** If the user provided a topic (e.g., `tango-res-team "Lead pipes"`), use it. If they typed `auto`, use "auto".
2. **Run Triage & Deep Research:**
   Execute the orchestrator script with the `--run-deep` flag. This will automatically brainstorm 10 ideas, triage to the Top 3, and run `deep_research.py` to ground them in reality.
   ```bash
   python3 cortex/res_team_orchestrator.py seed --run-deep "<topic or auto>"
   ```
3. **Capture Session Dir:** The script will output a newly created session directory (e.g., `SESSION_DIR=tango/2026-05-02_advanced_water...`). **Note this path.**

## Phase 1: The Grad Students (Inner Tango Loop)

You will now execute the highly rigorous `tango-research` inner loop for the curated survivors. 
**CRITICAL:** Before starting this phase, you MUST read `skills/tango-research/SKILL.md` to ensure you are following the exact adversarial physics-proving mechanism (binary rubrics, Driver/Critic debate, python Spikes).

Go into the `SESSION_DIR` and open `sprint_plan.md`. Treat this file as your checklist.

For **EACH** of the surviving 3 thread directories sequentially:

1. **Draft Rubric:** Read the goal/angle in the thread's `rubric.md`. Draft a complete `rubric.md` (using the standard Tango rules: `(phys)`, `(mfg)`, binary constraints).
2. **Sprint Loop:** You must act as the Driver and execute exactly **3 rounds** of the rigorous `tango-research` Driver/Critic loop for this thread. 
   - *Goal:* Not a perfect design, but actively proving out the physics and finding the boundaries and fatal flaws.
   - *Critic:* Send proposals to Gemini to evaluate against the strict rubric.
3. **Mid-Session Write-back:** The fatal flaws discovered here will be caught automatically during synthesis.

*Crucially: Because you run these serially, when you act as the Driver for Thread B, you already know why Thread A failed. Do not repeat Thread A's mistakes.*

## Phase 2: The Group Meeting (Synthesis)

Once all 3 threads have a final `arena.md`:

1. Run the synthesis and leaderboard update:
   ```bash
   python3 cortex/res_team_orchestrator.py synthesize --session_dir <SESSION_DIR>
   ```
2. The orchestrator will:
   - Rank the ideas.
   - Generate `exec_summary.md`.
   - Write breakthroughs, fatal flaws, and Immutable Principles to the Cortex (`vault.db`).
   - Update the Top-K Leaderboard.
3. Rebuild the vector index so the new principles are searchable:
   ```bash
   python3 cortex/reindex.py
   ```

## Phase 3: Presentation

1. Git add and commit the session.
   ```bash
   git add <SESSION_DIR>
   git commit -m "tango-res-team: complete sprint on <topic>"
   ```
2. Print the contents of `<SESSION_DIR>/exec_summary.md` to the user.
3. Inform the user that the Top-K Leaderboard and Immutable Principles have been updated in the Cortex.
