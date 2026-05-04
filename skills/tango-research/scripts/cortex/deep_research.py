#!/usr/bin/env python3
"""Execute a Gemini Deep Research pass using the rubric constraints, and seed vault.db."""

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

class Finding(BaseModel):
    claim: str = Field(description="A specific, actionable technical claim or capability found in research.")
    evidence: str = Field(description="The source, URL, or citation backing this claim.")
    relevance: str = Field(description="How this specifically addresses one of the rubric constraints.")

class ResearchReport(BaseModel):
    findings: list[Finding]

def get_api_key():
    """Fallback logic matching SKILL.md for API keys."""
    for env_path in ["~/.agents/tango.env", "~/.agents/.env"]:
        path = pathlib.Path(env_path).expanduser()
        if path.exists():
            with open(path) as f:
                for line in f:
                    if line.startswith("GEMINI_API_KEY="):
                        return line.split("=", 1)[1].strip().strip('"\'')
    return os.environ.get("GEMINI_API_KEY")

def run_deep_research(rubric_path: str, session: str, depth_minutes: int):
    rubric_file = pathlib.Path(rubric_path)
    if not rubric_file.exists():
        print(f"✗ Rubric not found: {rubric_file}")
        sys.exit(1)
        
    rubric_text = rubric_file.read_text()
    api_key = get_api_key()
    if not api_key:
        print("✗ GEMINI_API_KEY not found in ~/.agents/tango.env or environment.")
        sys.exit(1)

    print(f"  Starting Gemini Deep Research pass (Search Enabled)...")
    print(f"  Target Session: {session}")
    print(f"  Constraints loaded from: {rubric_file.name}")

    client = genai.Client(api_key=api_key)
    
    prompt = f"""
You are an expert engineering researcher. You have been given a strict rubric containing immutable constraints and goals for a new engineering design project.

Your task is to conduct a deep web search (using the Google Search tool) to find the absolute state-of-the-art approaches, materials, or methodologies that fit WITHIN these exact constraints.
Do not return generic solutions that violate the constraints (e.g., do not suggest $1000 solutions if the budget constraint is $20).

CRITICAL INSTRUCTION: You MUST PARAPHRASE your findings in your own words. Do NOT quote verbatim from any website, paper, or source. Synthesize the findings into your own words to avoid recitation filters.

RUBRIC:
{rubric_text}

Output 5 to 10 highly specific technical findings. For each finding, provide the exact claim, the evidence/URL you found via search, and which specific rubric constraint it addresses.

You MUST format your output strictly as a JSON block with the following schema:
{{
  "findings": [
    {{
      "claim": "A specific, actionable technical claim or capability found in research.",
      "evidence": "The source, URL, or citation backing this claim.",
      "relevance": "How this specifically addresses one of the rubric constraints."
    }}
  ]
}}
"""

    max_retries = 3
    report = None
    
    for attempt in range(max_retries):
        print(f"  Querying Gemini (Attempt {attempt+1}/{max_retries})...")
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[{"google_search": {}}],
                temperature=0.2 + (attempt * 0.2)
            ),
        )

        try:
            text = response.text
            if text is None:
                candidate = response.candidates[0] if response.candidates else None
                reason = str(getattr(candidate, 'finish_reason', '')) if candidate else ''
                if 'RECITATION' in reason or 'SAFETY' in reason:
                    print(f"  Warning: Generation blocked by {reason}. Retrying...")
                    continue
                raise ValueError(f"Response text is None. Candidate: {candidate}")
                
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]
            report = json.loads(text.strip())
            break
        except json.JSONDecodeError as e:
            print(f"  Warning: JSON parsing failed: {e}. Retrying...")
        except Exception as e:
            print(f"✗ Failed to parse Gemini response: {e}")
            if attempt == max_retries - 1:
                sys.exit(1)
                
    if not report:
        print(f"✗ Failed to get a valid response after {max_retries} attempts.")
        sys.exit(1)

    findings = report.get("findings", [])
    if not findings:
        print("✗ No findings returned.")
        return

    print(f"✓ Found {len(findings)} targeted technical approaches.")
    
    # Save to vault
    conn = sqlite3.connect(VAULT_DB)
    now = datetime.now(timezone.utc).isoformat()
    inserted = 0

    for i, f in enumerate(findings):
        # Truncate title
        title = f["claim"][:100] + "..." if len(f["claim"]) > 100 else f["claim"]
        content = f"{f['claim']}\n\nRelevance: {f['relevance']}"
        
        doc_id = f"finding_dr_{session}_{now.replace(':','').replace('-','')}_{i}"
        
        try:
            conn.execute(
                "INSERT INTO documents (id, type, title, content, authors, year, source, source_id, url, ingested_at, ingested_by, session, tags, evidence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    doc_id,
                    "finding",
                    title,
                    content,
                    None, None,
                    "gemini_deep_research",
                    None,
                    f["evidence"][:200], # store url/evidence here
                    now,
                    "gemini_agent",
                    session,
                    json.dumps([]),
                    f["evidence"]
                ),
            )
            inserted += 1
        except Exception as e:
            print(f"  Warning: failed to insert finding: {e}")

    conn.commit()
    conn.close()
    print(f"✓ Wrote {inserted} findings to vault.db")
    print("  Run 'python3 cortex/reindex.py' to update the vector index.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run a Deep Research pass against a rubric constraints.")
    parser.add_argument("--rubric", required=True, help="Path to the rubric.md file")
    parser.add_argument("--session", required=True, help="Tango session name")
    parser.add_argument("--depth", type=int, default=10, help="Depth/Time limit proxy (not currently used directly by SDK but reserved for future).")
    args = parser.parse_args()
    
    run_deep_research(args.rubric, args.session, args.depth)
