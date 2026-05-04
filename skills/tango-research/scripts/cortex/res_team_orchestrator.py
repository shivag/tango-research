#!/usr/bin/env python3
"""Tango Team Orchestrator: Auto-seeding, 4-axis meta-synthesis, and Top-K leaderboard."""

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

# --- Schemas ---

class EvaluatedThesis(BaseModel):
    id: str = Field(description="A short string ID for this direction, e.g., 'chemical_faradaic'")
    description: str = Field(description="Detailed 2-3 sentence description of the direction to explore.")
    angle: str = Field(description="The unique angle or approach (e.g., 'Biological', 'Mechanical', 'Chemical').")
    fatal_flaw: str = Field(description="If this idea has a fatal physics/kinetics/scaling flaw, describe it. Otherwise put 'None'.")
    is_viable: bool = Field(description="True ONLY if NO fatal flaw exists and the idea is highly viable.")

class TriageResult(BaseModel):
    evaluated_ideas: list[EvaluatedThesis] = Field(description="Exactly 10 wildly divergent ideas with their heuristic evaluations.")

class RankedIdea(BaseModel):
    title: str
    description: str
    ev: int = Field(description="Expected Value (1-10): Impact if successful.")
    simplicity: int = Field(description="Simplicity (1-10): How easy it is to test physically.")
    viability: int = Field(description="Viability (1-10): Physics and engineering realism.")
    big_leap: int = Field(description="Big Leap (1-10): Is this a massive structural shift?")
    total_score: int = Field(description="Sum of the 4 axes.")
    rationale: str

class Leaderboard(BaseModel):
    top_ideas: list[RankedIdea]
    mutant_idea: RankedIdea = Field(description="A divergent mutant idea created by merging two other ideas.")

class SynthesisReport(BaseModel):
    eli12: str = Field(description="1-paragraph ELI12 executive summary.")
    the_problem: str = Field(description="2-3 sentences on the core bottleneck.")
    the_technical_core: str = Field(description="How the winning thread solves it, and why others failed.")
    next_steps: list[str] = Field(description="3 actionable next steps.")
    fatal_flaws: list[str] = Field(description="Specific flaws to write to the cortex.")
    breakthroughs: list[str] = Field(description="Core breakthroughs to write to the cortex.")
    immutable_principles: list[str] = Field(description="Extracted principles that future sessions must never violate.")
    unexplored_tangents: list[str] = Field(description="New, totally different ideas discovered tangentially during research.")

# --- Helpers ---

def get_api_key():
    for env_path in ["~/.agents/tango.env", "~/.agents/.env"]:
        path = pathlib.Path(env_path).expanduser()
        if path.exists():
            with open(path) as f:
                for line in f:
                    if line.startswith("GEMINI_API_KEY="):
                        return line.split("=", 1)[1].strip().strip('"\'')
    return os.environ.get("GEMINI_API_KEY")

def connect_db():
    conn = sqlite3.connect(VAULT_DB)
    conn.row_factory = sqlite3.Row
    return conn

# --- Core Logic ---

def seed(topic: str, project: str = "general"):
    api_key = get_api_key()
    if not api_key:
        print("✗ GEMINI_API_KEY not found.")
        sys.exit(1)
    
    conn = connect_db()
    
    client = genai.Client(api_key=api_key)
    
    # Auto-seeding logic if topic is empty
    if not topic or topic == "auto":
        print("  Auto-seeding mode active. Querying leaderboard...")
        top_idea = conn.execute("SELECT title, content FROM documents WHERE type='promising_idea' ORDER BY year DESC LIMIT 1").fetchone()
        if top_idea:
            topic = f"{top_idea['title']}: {top_idea['content']}"
            print(f"  Selected top idea: {topic}")
        else:
            print("  No top ideas found. Initiating Cold-Start generative seeding...")
            recent_docs = conn.execute("SELECT type, title, content FROM documents WHERE type IN ('finding', 'paper') ORDER BY ingested_at DESC LIMIT 5").fetchall()
            if recent_docs:
                docs_text = "\n".join([f"- [{d['type']}] {d['title']}: {d['content'][:200]}..." for d in recent_docs])
                prompt = f"Our lab's idea leaderboard is empty. Based on these 5 most recently ingested documents, generate a highly relevant, single 5-10 word engineering problem/topic for our next research sprint:\n\n{docs_text}"
                resp = client.models.generate_content(model='gemini-2.5-flash', contents=prompt, config=types.GenerateContentConfig(temperature=0.7))
                topic = resp.text.strip()
                print(f"  Cold-Start generated topic: {topic}")
            else:
                print("  No recent docs found either. Falling back to default: 'Advanced Water Filtration'")
                topic = "Advanced Water Filtration"

    # Query Cortex for immutable principles
    principles = conn.execute("SELECT content FROM documents WHERE type='immutable_principle' LIMIT 10").fetchall()
    principle_text = "\n".join([f"- {p['content']}" for p in principles]) if principles else "None yet."

    # Query Cortex for existing promising ideas to branch off
    ideas = conn.execute("SELECT title, content FROM documents WHERE type='promising_idea' ORDER BY year DESC LIMIT 5").fetchall()
    promising_text = "\n".join([f"- {i['title']}: {i['content']}" for i in ideas]) if ideas else "None yet."

    prompt = f"""
You are the Principal Investigator (PI) of an advanced engineering lab. We are investigating the following topic:
TOPIC: {topic}

Here are the immutable principles discovered from our past failures in the lab. YOU MUST NOT propose any direction that violates these principles:
{principle_text}

Here are the top Promising Ideas currently on our lab's leaderboard. Use these as a starting point to branch off or combine into your new divergent directions:
{promising_text}

PHASE 1: BRAINSTORMING
Brainstorm EXACTLY 10 wildly different, parallel technical directions to solve this problem. Push the boundaries of physics, materials, and chemistry.

PHASE 2: FATAL FLAW HEURISTIC CHECK
For each of the 10 ideas, perform a rapid heuristic check. Does this violate fundamental thermodynamics, kinetics (e.g., takes 4 hours for a 5-second flow), conductivity limits, or scale?
If it does, explain the fatal flaw and mark it as NOT viable.
If it survives the physics check, mark it as highly viable.
    """
    
    print("  Generating 10 divergent theses and performing 1-shot Triage...")
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=TriageResult,
            temperature=0.7
        ),
    )
    
    data = json.loads(response.text)
    evaluated_ideas = data.get("evaluated_ideas", [])
    
    session_slug = topic[:20].replace(" ", "_").lower().strip("_")
    session_name = f"{datetime.now().strftime('%Y-%m-%d')}_{session_slug}"
    base_dir = pathlib.Path.home() / "code" / project / "tango" / session_name
    base_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"✓ Created session: {session_name}")
    
    now = datetime.now(timezone.utc).isoformat()
    survivors = []
    failed_count = 0
    
    for idea in evaluated_ideas:
        if idea["is_viable"]:
            survivors.append(idea)
        else:
            # Log failure to cortex
            failed_count += 1
            flaw_text = f"Idea: {idea['description']}\n\nFatal Flaw: {idea['fatal_flaw']}"
            doc_id = f"finding_{session_slug}_{now.replace(':','').replace('-','')}_{hash(idea['id'])%1000000}"
            conn.execute(
                "INSERT INTO documents (id, type, title, content, source, ingested_at, ingested_by, session, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (doc_id, "finding", f"Fatal Flaw: {idea['id']}", flaw_text, "pi_agent_triage", now, "pi_agent", session_slug, json.dumps(["triage_failure"]))
            )
            
    conn.commit()
    print(f"  Triaged 10 ideas: {failed_count} killed by physics. {len(survivors)} survived.")
    
    # Take top 3 survivors (or less if fewer survived)
    top_survivors = survivors[:3]
    
    if not top_survivors:
        print("✗ ALL 10 ideas failed the heuristic check! The problem might be physically impossible under current constraints.")
        sys.exit(1)
    
    sprint_plan = f"# Sprint Plan: {topic}\n\nThe PI generated 10 ideas and immediately triaged {failed_count} of them for physics violations. The following Top {len(top_survivors)} surviving ideas are ready for rigorous Deep Research.\n\n"
    
    for t in top_survivors:
        thread_dir = base_dir / f"thread_{t['id']}"
        thread_dir.mkdir(exist_ok=True)
        test_content = f"""#!/usr/bin/env python3
# Goal: {t['description']}
# Direction: {t['angle']}

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'models')))

try:
    from proposed_model import calculate_metrics
except ImportError:
    print("FAIL: models/proposed_model.py not found or missing calculate_metrics().")
    sys.exit(1)

def test_constraints():
    print("Running Constraint Tests...")
    metrics = calculate_metrics()
    
    # Add your assert statements here based on physical/biological constraints.
    # Example: assert 'energy' in metrics, "Model must output energy"

    print("PASS: All constraints met.")
    
if __name__ == "__main__":
    test_constraints()
"""
        (thread_dir / "test_constraints.py").write_text(test_content)
        (thread_dir / "models").mkdir(exist_ok=True)
        print(f"  -> Curated Top Thread: {thread_dir.name} ({t['angle']})")
        sprint_plan += f"- [ ] **Thread `{t['id']}`** ({t['angle']}): {t['description']}\n"
        
    (base_dir / "sprint_plan.md").write_text(sprint_plan)
    print(f"✓ Generated sprint_plan.md with Top {len(top_survivors)} ideas.")
    print(f"\nSESSION_DIR={base_dir}")
    return base_dir, top_survivors

def synthesize(session_dir: str):
    base_dir = pathlib.Path(session_dir)
    if not base_dir.exists():
        print(f"✗ Session dir not found: {base_dir}")
        sys.exit(1)
        
    api_key = get_api_key()
    client = genai.Client(api_key=api_key)
    
    arenas = {}
    for d in base_dir.iterdir():
        if d.is_dir() and d.name.startswith("thread_"):
            arena_file = d / "arena.md"
            if arena_file.exists():
                arenas[d.name] = arena_file.read_text()
                
    if not arenas:
        print("✗ No arena.md files found in threads.")
        sys.exit(1)
        
    print("  Holding group meeting (Synthesizing threads)...")
    
    arenas_text = ""
    for name, content in arenas.items():
        arenas_text += f"\n\n=== {name} ===\n{content}\n"
        
    prompt = f"""
You are the Principal Investigator. Your 3 grad students just returned with their research reports.
Read their reports and synthesize them.

REPORTS:
{arenas_text}

Evaluate them based on technical feasibility, physics limits, and scalability/cost.
Produce an Executive Summary containing:
1. An ELI12 summary.
2. The core problem bottleneck.
3. The technical core (which thread won and why the others failed).
4. Next actionable steps.
5. Extract specific fatal flaws and core breakthroughs.
6. Extract ANY Immutable Principles. IMPORTANT: Format these as `PRINCIPLE: <domain>/<specific_metric> <operator> <value> | SOURCE: <script_name>`. (e.g. `PRINCIPLE: pfas/atomization_energy >= 5.8 kWh/1000gal | SOURCE: proposed_model.py`).
7. Unexplored Tangents: Did any failed approach reveal a cool idea for a DIFFERENT problem? Extract it.
    """
    
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=SynthesisReport,
            temperature=0.2
        ),
    )
    
    report = json.loads(response.text)
    
    # Write exec summary
    exec_summary = f"""# Executive Summary: {base_dir.name}

## ELI12
{report.get("eli12", "")}

## The Problem
{report.get("the_problem", "")}

## The Technical Core
{report.get("the_technical_core", "")}

## Next Steps
"""
    for step in report.get("next_steps", []):
        exec_summary += f"- {step}\n"
        
    (base_dir / "exec_summary.md").write_text(exec_summary)
    print("✓ Wrote exec_summary.md")
    
    # Meta-writeback to Cortex
    conn = connect_db()
    now = datetime.now(timezone.utc).isoformat()
    session_slug = base_dir.name
    
    project_name = base_dir.parent.parent.name
    
    def insert_doc(dtype, title, content, custom_tags=None):
        doc_id = f"{dtype}_{session_slug}_{now.replace(':','').replace('-','')}_{hash(title + content)%1000000}"
        tags = custom_tags if custom_tags else []
        conn.execute(
            "INSERT INTO documents (id, type, title, content, authors, year, source, source_id, url, ingested_at, ingested_by, session, tags, evidence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (doc_id, dtype, title[:100], content, None, None, "tango_team", None, None, now, "pi_agent", session_slug, json.dumps(tags), None)
        )
        
    for flaw in report.get("fatal_flaws", []):
        insert_doc("finding", "Fatal Flaw", flaw)
    for bt in report.get("breakthroughs", []):
        insert_doc("finding", "Breakthrough", bt)
    for ip in report.get("immutable_principles", []):
        insert_doc("immutable_principle", "Immutable Principle", ip)
        
    # Write unexplored tangents directly as promising ideas so they get picked up in the leaderboard run
    new_tangents = report.get("unexplored_tangents", [])
    for tangent in new_tangents:
        insert_doc("promising_idea", "Unexplored Tangent", tangent, custom_tags=["tangent", f"project:{project_name}"])
        
    conn.commit()
    print(f"✓ Compounded knowledge into vault.db (including {len(new_tangents)} open tangents)")
    
    # Update Leaderboard
    update_leaderboard(client, conn, report.get("eli12", ""), base_dir, project_name)

def update_leaderboard(client, conn, recent_summary: str, base_dir: pathlib.Path, project_name: str):
    print(f"  Updating Top-K Leaderboard for project '{project_name}'...")
    
    existing = conn.execute("SELECT title, content FROM documents WHERE type='promising_idea' AND tags LIKE ?", (f"%project:{project_name}%",)).fetchall()
    ideas_text = f"RECENT CONTEXT:\n{recent_summary}\n\nEXISTING IDEAS & TANGENTS:\n"
    for r in existing:
        ideas_text += f"- {r['title']}: {r['content']}\n"
        
    # Load catalyst persona if exists
    catalyst_text = "Act as a divergent thinker."
    cat_path = pathlib.Path("cortex/judges/catalyst.md")
    if cat_path.exists():
        catalyst_text = cat_path.read_text()
        
    prompt = f"""
You are the Lab Director acting alongside The Catalyst.

CATALYST PERSONA:
{catalyst_text}

Review the existing ideas and new tangents. Rank the absolute top 5 most promising ideas for future research.
You MUST use the following 4-Axis scoring mechanism (1-10 for each):
- Expected Value (EV)
- Simplicity (ease of physical testing)
- Viability (physics realism)
- Big Leap (is it a paradigm shift?)

Finally, acting as the Catalyst, take two distinct ideas and FORCE them together into a "Mutant Idea" that scores extremely high on the Big Leap axis.

IDEAS TO RANK:
{ideas_text}
    """
    
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Leaderboard,
            temperature=0.4
        ),
    )
    
    lb = json.loads(response.text)
    
    # Wipe old promising ideas for THIS PROJECT only
    conn.execute("DELETE FROM documents WHERE type='promising_idea' AND tags LIKE ?", (f"%project:{project_name}%",))
    now = datetime.now(timezone.utc).isoformat()
    
    all_ideas = lb.get("top_ideas", [])
    if lb.get("mutant_idea"):
        mutant = lb.get("mutant_idea")
        mutant["title"] = "[MUTANT] " + mutant.get("title", "Mutant Idea")
        all_ideas.append(mutant)
        
    for i, idea in enumerate(all_ideas):
        doc_id = f"promising_idea_{now.replace(':','').replace('-','')}_{i}"
        
        # Build composite content
        content = f"{idea.get('description', '')}\n\nRationale: {idea.get('rationale', '')}\nEV:{idea.get('ev')}/10 | Simplicity:{idea.get('simplicity')}/10 | Viability:{idea.get('viability')}/10 | Leap:{idea.get('big_leap')}/10"
        
        total_score = idea.get('total_score', 0)
        
        conn.execute(
            "INSERT INTO documents (id, type, title, content, year, source, ingested_at, ingested_by, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (doc_id, "promising_idea", idea["title"], content, int(total_score), "tango_team", now, "pi_agent", json.dumps(["leaderboard", f"project:{project_name}"]))
        )
    conn.commit()
    conn.close()
    
    # Generate Markdown Leaderboard
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    leaderboard_md = "# Project Top Ideas & Leaderboard\n\n"
    leaderboard_md += f"*Auto-generated and re-ranked after every Tango session. Last Updated: {now_str}*\n\n"
    for idea in all_ideas:
        leaderboard_md += f"## {idea['title']}\n"
        leaderboard_md += f"**Generated At:** {now_str}\n\n"
        leaderboard_md += f"**Description (ELI5):** {idea.get('description', '')}\n\n"
        leaderboard_md += f"**Impact & Rationale:** {idea.get('rationale', '')}\n\n"
        leaderboard_md += f"**Scores:** EV: {idea.get('ev')}/10 | Simplicity: {idea.get('simplicity')}/10 | Viability: {idea.get('viability')}/10 | Leap: {idea.get('big_leap')}/10 | **Total: {idea.get('total_score', 0)}**\n\n"
        leaderboard_md += "---\n\n"
        
    (base_dir.parent / "PROJECT_LEADERBOARD.md").write_text(leaderboard_md)
    print(f"✓ Wrote PROJECT_LEADERBOARD.md to {base_dir.parent}")
    
    print("✓ Updated 4-Axis Top-K Leaderboard in Cortex.")
    print("  Run 'python3 cortex/reindex.py' to update the vector index.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tango Team Orchestrator")
    subparsers = parser.add_subparsers(dest="command")
    
    seed_parser = subparsers.add_parser("seed", help="Generate theses, triage, and setup team workspace")
    seed_parser.add_argument("topic", nargs="?", default="auto", help="Topic to research, or 'auto' to use leaderboard")
    seed_parser.add_argument("--project", default="general", help="Project name to nest the session under (e.g. pfas_project)")
    seed_parser.add_argument("--run-deep", action="store_true", help="Automatically run deep_research.py for the survivors")
    
    synth_parser = subparsers.add_parser("synthesize", help="Group meeting synthesis and leaderboard update")
    synth_parser.add_argument("--session_dir", required=True, help="Path to tango team session directory")
    
    args = parser.parse_args()
    
    if args.command == "seed":
        session_dir, survivors = seed(args.topic, args.project)
        if args.run_deep:
            import subprocess
            print("\n==============================================")
            print("  Automated Pipeline: Running Deep Research")
            print("==============================================")
            for t in survivors:
                rubric_path = session_dir / f"thread_{t['id']}" / "test_constraints.py"
                session_name = f"{session_dir.name}_{t['id']}"
                print(f"\n> Running Deep Research for Thread: {t['id']}")
                deep_research_path = str(pathlib.Path(__file__).resolve().parent / "deep_research.py")
                subprocess.run([sys.executable, deep_research_path, "--rubric", str(rubric_path), "--session", session_name])
            print("\n✓ Deep Research complete for all surviving threads.")
    elif args.command == "synthesize":
        synthesize(args.session_dir)
    else:
        parser.print_help()
