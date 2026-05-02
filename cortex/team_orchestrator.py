#!/usr/bin/env python3
"""Tango Team Orchestrator: Handles auto-seeding, meta-synthesis, and top-K leaderboard."""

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

class Thesis(BaseModel):
    id: str = Field(description="A short string ID for this direction, e.g., 'chemical_faradaic'")
    description: str = Field(description="Detailed 2-3 sentence description of the direction to explore.")
    angle: str = Field(description="The unique angle or approach (e.g., 'Biological', 'Mechanical', 'Chemical').")

class ThesesList(BaseModel):
    theses: list[Thesis]

class RankedIdea(BaseModel):
    title: str
    description: str
    score: int = Field(description="Score from 1-100 based on viability and cost.")
    rationale: str

class Leaderboard(BaseModel):
    top_ideas: list[RankedIdea]

class SynthesisReport(BaseModel):
    eli12: str = Field(description="1-paragraph ELI12 executive summary.")
    the_problem: str = Field(description="2-3 sentences on the core bottleneck.")
    the_technical_core: str = Field(description="How the winning thread solves it, and why others failed.")
    next_steps: list[str] = Field(description="3 actionable next steps.")
    fatal_flaws: list[str] = Field(description="Specific flaws to write to the cortex.")
    breakthroughs: list[str] = Field(description="Core breakthroughs to write to the cortex.")
    immutable_principles: list[str] = Field(description="Extracted principles that future sessions must never violate.")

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

def seed(topic: str):
    api_key = get_api_key()
    if not api_key:
        print("✗ GEMINI_API_KEY not found.")
        sys.exit(1)
    
    conn = connect_db()
    
    # Auto-seeding logic if topic is empty
    if not topic or topic == "auto":
        print("  Auto-seeding mode active. Querying leaderboard...")
        top_idea = conn.execute("SELECT title, content FROM documents WHERE type='promising_idea' ORDER BY year DESC LIMIT 1").fetchone()
        if top_idea:
            topic = f"{top_idea['title']}: {top_idea['content']}"
            print(f"  Selected top idea: {topic}")
        else:
            print("  No top ideas found. Falling back to default: 'Advanced Water Filtration'")
            topic = "Advanced Water Filtration"

    # Query Cortex for immutable principles
    principles = conn.execute("SELECT content FROM documents WHERE type='immutable_principle' LIMIT 10").fetchall()
    principle_text = "\n".join([f"- {p['content']}" for p in principles]) if principles else "None yet."

    client = genai.Client(api_key=api_key)
    prompt = f"""
You are the Principal Investigator (PI) of an advanced engineering lab. We are investigating the following topic:
TOPIC: {topic}

Here are the immutable principles discovered from our past failures in the lab. YOU MUST NOT propose any direction that violates these principles:
{principle_text}

Generate exactly 3 radically different technical directions (theses) to explore to solve this problem. For example, one chemical, one mechanical, one topological.
    """
    
    print("  Generating 3 parallel theses...")
    response = client.models.generate_content(
        model='gemini-2.5-pro',
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ThesesList,
            temperature=0.7
        ),
    )
    
    data = json.loads(response.text)
    theses = data.get("theses", [])
    
    # Write the output as a JSON line so bash scripts can parse it easily, 
    # or just create the directories right here.
    session_slug = topic[:20].replace(" ", "_").lower().strip("_")
    session_name = f"{datetime.now().strftime('%Y-%m-%d')}_{session_slug}"
    base_dir = pathlib.Path("tango") / session_name
    base_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"✓ Created session: {session_name}")
    
    # Write the theses to a manifest
    manifest_path = base_dir / "team_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(theses, f, indent=2)
    
    for t in theses:
        thread_dir = base_dir / f"thread_{t['id']}"
        thread_dir.mkdir(exist_ok=True)
        (thread_dir / "rubric.md").write_text(f"# Goal: {t['description']}\n\nDirection: {t['angle']}\n")
        print(f"  -> Created thread: {thread_dir.name} ({t['angle']})")
        
    print(f"\nSESSION_DIR={base_dir}")

def synthesize(session_dir: str):
    base_dir = pathlib.Path(session_dir)
    if not base_dir.exists():
        print(f"✗ Session dir not found: {base_dir}")
        sys.exit(1)
        
    api_key = get_api_key()
    client = genai.Client(api_key=api_key)
    
    # Gather all arena.md files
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
6. Extract ANY Immutable Principles (e.g., "316L cannot be printed below 0.8mm walls reliably") to save for the future.
    """
    
    response = client.models.generate_content(
        model='gemini-2.5-pro',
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
    conn = sqlite3.connect(VAULT_DB)
    now = datetime.now(timezone.utc).isoformat()
    session_slug = base_dir.name
    
    def insert_doc(dtype, title, content):
        doc_id = f"{dtype}_{session_slug}_{now.replace(':','').replace('-','')}_{hash(title)%10000}"
        conn.execute(
            "INSERT INTO documents (id, type, title, content, authors, year, source, source_id, url, ingested_at, ingested_by, session, tags, evidence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (doc_id, dtype, title[:100], content, None, None, "tango_team", None, None, now, "pi_agent", session_slug, json.dumps([]), None)
        )
        
    for flaw in report.get("fatal_flaws", []):
        insert_doc("finding", "Fatal Flaw", flaw)
    for bt in report.get("breakthroughs", []):
        insert_doc("finding", "Breakthrough", bt)
    for ip in report.get("immutable_principles", []):
        insert_doc("immutable_principle", "Immutable Principle", ip)
        
    conn.commit()
    print("✓ Compounded knowledge into vault.db (flaws, breakthroughs, principles)")
    
    # Update Leaderboard
    update_leaderboard(client, conn, report.get("eli12", ""), session_slug)

def update_leaderboard(client, conn, new_idea: str, session_slug: str):
    print("  Updating Top-K Leaderboard...")
    # Get existing ideas
    existing = conn.execute("SELECT title, content FROM documents WHERE type='promising_idea'").fetchall()
    ideas_text = f"NEW IDEA FROM RECENT SESSION:\n{new_idea}\n\nEXISTING IDEAS:\n"
    for r in existing:
        ideas_text += f"- {r['title']}: {r['content']}\n"
        
    prompt = f"""
You are the Lab Director. Review the new idea and the existing leaderboard of promising ideas.
Rank the absolute top 5 most promising ideas for future research. Focus on technical viability and impact.

IDEAS:
{ideas_text}
    """
    
    response = client.models.generate_content(
        model='gemini-2.5-pro',
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Leaderboard,
            temperature=0.2
        ),
    )
    
    lb = json.loads(response.text)
    
    # Wipe old promising ideas and insert new Top-K
    conn.execute("DELETE FROM documents WHERE type='promising_idea'")
    now = datetime.now(timezone.utc).isoformat()
    for i, idea in enumerate(lb.get("top_ideas", [])):
        doc_id = f"promising_idea_{now.replace(':','').replace('-','')}_{i}"
        conn.execute(
            "INSERT INTO documents (id, type, title, content, year, source, ingested_at, ingested_by, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (doc_id, "promising_idea", idea["title"], idea["description"], int(idea["score"]), "tango_team", now, "pi_agent", json.dumps(["leaderboard"]))
        )
    conn.commit()
    conn.close()
    
    print("✓ Updated Top-K Leaderboard in Cortex.")
    print("  Run 'python3 cortex/reindex.py' to update the vector index.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tango Team Orchestrator")
    subparsers = parser.add_subparsers(dest="command")
    
    seed_parser = subparsers.add_parser("seed", help="Generate 3 theses and setup team workspace")
    seed_parser.add_argument("topic", nargs="?", default="auto", help="Topic to research, or 'auto' to use leaderboard")
    
    synth_parser = subparsers.add_parser("synthesize", help="Group meeting synthesis and leaderboard update")
    synth_parser.add_argument("--session_dir", required=True, help="Path to tango team session directory")
    
    args = parser.parse_args()
    
    if args.command == "seed":
        seed(args.topic)
    elif args.command == "synthesize":
        synthesize(args.session_dir)
    else:
        parser.print_help()
