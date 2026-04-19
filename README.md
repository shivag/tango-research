# tango-research

An adversarial research loop for AI coding agents, inspired by [Karpathy's Autoresearch](https://x.com/karpathy/status/1937902205765607626).

**The agent is the Driver**, proposing improvements to a research document. **Gemini is the Critic**, evaluating every proposal via API. **Every quantitative claim must be grounded by an executable Python "spike"** — no hand-waving math or physics.

The output of a session is a research artifact (`arena.md`) plus a transparent evolution trail (`rubric.md`, `debate_log.md`, `spikes/`) that shows exactly which claims survived adversarial critique and why.

Packaged as an [agentskills.io](https://agentskills.io) / [skills.sh](https://skills.sh) skill, so it works across Claude Code, Cursor, Gemini CLI, OpenCode, Cline, Codex, and any other agent that reads the common `SKILL.md` format.

---

## Install

```bash
npx skills add shivag/tango-research
```

That's it. The [`skills` CLI](https://github.com/vercel-labs/skills) drops `SKILL.md` into `.agents/skills/tango-research/` (the universal location read by Antigravity, Cursor, Gemini CLI, Amp, Cline, Codex, Firebender, GitHub Copilot, Kimi Code CLI, OpenCode, Warp) and symlinks it into `.claude/skills/` for Claude Code.

Flags:
- `-g` / `--global` — install to `~/.agents/skills/` instead of the current project
- `--agent claude-code cursor` — restrict to specific agents
- `--skill tango-research` — explicit skill selection (only needed if a repo ships multiple skills)

Browse the skill on [skills.sh/shivag/tango-research/tango-research](https://skills.sh/shivag/tango-research/tango-research).

---

## Prerequisites

The skill calls **Gemini 2.5 Pro** as the critic, so you need a Gemini API key. Create `~/.agents/tango.env` (preferred — scopes cleanly with [skills-watch](https://github.com/shivag/skills-watch) or any runtime guard) with:

```
GEMINI_API_TANGO_KEY=your-key-here
```

`~/.agents/.env` is also accepted as a legacy fallback for users who keep a shared key-wallet. (`GEMINI_API_KEY` is accepted as a variable-name fallback in either file.) Get a key at [aistudio.google.com](https://aistudio.google.com/apikey).

You also need Python 3 and the `google-genai` package:

```bash
pip install google-genai
```

---

## Usage

In any git-tracked project, trigger the skill:

- **Claude Code:** mention tango-research or say "run tango-research on <goal>"
- **Cursor / Gemini CLI / others:** same — the skill's description triggers on intent

Example prompt:

> run tango-research: design a passive pressure regulator for a 3-inch PVC stack

The agent will:

1. Bootstrap a session folder (`tango/<YYYY-MM-DD>_<slug>/`) and draft a rubric based on your project's existing files.
2. Send the rubric to Gemini for adversarial attack (2 rounds).
3. **Stop and ask for your approval** before entering the Tango loop.
4. Run up to 10 rounds of proposal → critique → spike → verdict, committing to git after every round.
5. Run a **constraint audit** every 3 rounds (or on demand) to flag whether you're over-constrained.
6. Converge when every rubric item passes and you approve the final arena.

Intermediate STOPs are built in — the loop pauses for your judgment whenever Gemini proposes a harder rubric level, whenever the loop deadlocks on a single item, and whenever the constraint audit flags a verdict flip.

---

## What you get

Every session produces:

- **`rubric.md`** — binary pass/fail constraints and goals. Every constraint is tagged `(phys)`, `(mfg: <vendor>)`, `(op: <product-choice>)`, or `(inherent)` so the loop can tell a hard wall from a soft choice.
- **`arena.md`** — the research doc itself, topped with an ELI12 summary that updates every round.
- **`debate_log.md`** — full record of every ACCEPT/REJECT verdict and why.
- **`spikes/`** — self-contained Python scripts that print numerical evidence for every quantitative claim, with captured stdout.

---

## Why this exists

Most "AI research assistants" hallucinate plausible-sounding numbers. Tango assumes adversarial critique by default: every quantitative claim in `arena.md` was challenged by a separate model with access to the full rubric, and defended with a runnable script whose output is committed to the repo. When you hand someone an arena, they can re-run every spike and see the debate log that produced every number.

---

## Skill format

This repo follows the [agentskills.io](https://agentskills.io) spec — a single `SKILL.md` per skill with YAML frontmatter. Layout:

```
tango-research/
└── skills/
    └── tango-research/
        └── SKILL.md
```

No manifest, no publish step. skills.sh indexes public GitHub repos directly; push a new commit and it propagates.

---

## License

MIT. See [LICENSE](./LICENSE).
