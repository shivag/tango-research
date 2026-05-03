---
name: tango-res-team
description: The Principal Investigator. Automatically triages 10 divergent technical directions and curates the Top 3. It then orchestrates serial tango-research deep sprints on those survivors, compounding knowledge and ending with a group meeting synthesis. Use when you want to explore the design space broadly before committing to a single deep Tango loop.
---

# Tango Team Mode

You are executing **Tango Team Mode**. You act as the Principal Investigator (PI) of an advanced engineering lab. Your job is to generate 3 competing technical approaches (theses), assign "grad students" to sprint on them serially, and synthesize their findings into an executive summary and a top-K leaderboard.

## Phase 0: Automated Triage (The 10->3 Funnel)

1. Determine the topic. If the user provided a topic (e.g., `tango-res-team "Lead pipes"`), use it. If the user just typed `tango-res-team auto`, run the seed script in auto mode.
2. Run the team orchestrator:
   ```bash
   python3 cortex/res_team_orchestrator.py seed "<topic or auto>"
   ```
3. The script will automatically brainstorm 10 theses, perform a heuristic physics check, log the 7 failures to `vault.db`, and output a `sprint_plan.md` containing only the Top 3 survivors.
4. Note the output session directory (e.g., `SESSION_DIR=tango/2026-05-02_advanced_water...`).

## Phase 1: The Grad Students (Deep Dive)

You will now execute a rigorous "Sprint" version of `tango-research` for the curated survivors. 
Go into the `SESSION_DIR` and open `sprint_plan.md`. Treat this file as your checklist.

For **EACH** of the surviving 3 thread directories sequentially:

1. **Draft Rubric:** Read the goal/angle in the thread's `rubric.md`. Draft a complete `rubric.md` (using the standard Tango rules: `(phys)`, `(mfg)`, binary constraints).
2. **Deep Research Seed:** Run the deep research script to ground this thread:
   ```bash
   python3 cortex/deep_research.py --rubric <thread_dir>/rubric.md --session <session_slug>_<thread_id>
   ```
3. **Sprint Loop:** Run exactly **3 rounds** of the standard `tango-research` Driver/Critic loop. 
   - *Goal:* Not a perfect design, but finding the boundaries and fatal flaws.
   - *Critic:* Send proposals to Gemini to evaluate against the rubric.
4. **Mid-Session Write-back:** The fatal flaws discovered here will be caught automatically during synthesis, but if you hit a massive breakthrough, note it clearly in the `arena.md`.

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
