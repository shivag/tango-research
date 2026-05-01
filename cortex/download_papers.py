#!/usr/bin/env python3
"""Try to download full-text PDFs for papers in vault.db.

Pipeline per paper:
  1. Resolve DOI: title → Crossref
  2. Try Unpaywall by DOI (free, ~50% hit rate for OA)
  3. Fall back: arXiv title search
  4. Download PDF → ~/.cortex/papers/<doc_id>.pdf, set documents.pdf_path

Unpaywall asks for a polite email; uses the one from CLAUDE.md.
Crossref also asks for a mailto — same email goes in the User-Agent.
"""
import os, sys, pathlib

_venv_dir = pathlib.Path.home() / ".venv-cortex"
_venv_py = _venv_dir / "bin" / "python3"
if _venv_py.exists() and pathlib.Path(sys.prefix) != _venv_dir:
    os.execv(str(_venv_py), [str(_venv_py)] + sys.argv)

import argparse
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher

import requests
try:
    import pysqlite3 as sqlite3
except ImportError:
    import sqlite3

VAULT_DB = pathlib.Path.home() / ".cortex" / "vault.db"
PAPERS_DIR = pathlib.Path.home() / ".cortex" / "papers"
EMAIL = "maduravada@gmail.com"
# Polite UA for APIs that ask for it (Crossref, Unpaywall)
POLITE_UA = f"tango-cortex/0.1 (mailto:{EMAIL})"
# Realistic browser UA for publisher PDF endpoints that block automated clients
BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

CROSSREF_API = "https://api.crossref.org/works"
UNPAYWALL_API = "https://api.unpaywall.org/v2"
OPENALEX_API = "https://api.openalex.org/works"
ARXIV_API = "http://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
SCIHUB_MIRRORS = ["https://sci-hub.se", "https://sci-hub.st", "https://sci-hub.ru", "https://sci-hub.ee"]


def normalize(s):
    return " ".join(re.sub(r"[^\w\s]", " ", (s or "").lower()).split())


def ensure_pdf_path_column(conn):
    cols = [r[1] for r in conn.execute("PRAGMA table_info(documents)").fetchall()]
    if "pdf_path" not in cols:
        conn.execute("ALTER TABLE documents ADD COLUMN pdf_path TEXT")
        conn.commit()
        print("✓ Added pdf_path column to documents")


def resolve_doi(title, session):
    """Title → DOI via Crossref. Returns DOI string or None."""
    try:
        r = session.get(
            CROSSREF_API,
            params={"query.title": title, "rows": 3},
            headers={"User-Agent": POLITE_UA},
            timeout=20,
        )
        r.raise_for_status()
        items = r.json().get("message", {}).get("items", [])
    except Exception as e:
        print(f"    crossref err: {e}")
        return None
    norm_orig = normalize(title)
    for it in items:
        cand = it.get("title", [""])[0]
        if SequenceMatcher(None, norm_orig, normalize(cand)).ratio() >= 0.85:
            return it.get("DOI")
    return None


def unpaywall_pdf(doi, session):
    """DOI → OA PDF URL via Unpaywall. None if no OA copy."""
    if not doi:
        return None
    try:
        r = session.get(
            f"{UNPAYWALL_API}/{urllib.parse.quote(doi)}",
            params={"email": EMAIL},
            headers={"User-Agent": POLITE_UA},
            timeout=20,
        )
        if r.status_code == 404:
            return None
        r.raise_for_status()
        loc = r.json().get("best_oa_location")
        if loc:
            return loc.get("url_for_pdf") or loc.get("url")
    except Exception as e:
        print(f"    unpaywall err: {e}")
    return None


def openalex_pdf(doi, session):
    """DOI → OA PDF URL via OpenAlex. Independent of Unpaywall, often catches different papers."""
    if not doi:
        return None
    try:
        r = session.get(
            f"{OPENALEX_API}/https://doi.org/{urllib.parse.quote(doi)}",
            params={"mailto": EMAIL},
            headers={"User-Agent": POLITE_UA},
            timeout=20,
        )
        if r.status_code == 404:
            return None
        r.raise_for_status()
        data = r.json()
        loc = data.get("best_oa_location") or data.get("primary_location")
        if loc:
            url = loc.get("pdf_url") or loc.get("landing_page_url")
            if url and (loc.get("is_oa") or loc.get("oa_url")):
                return url
    except Exception as e:
        print(f"    openalex err: {e}")
    return None


def arxiv_pdf(title):
    """Title → arXiv PDF URL if a high-similarity match exists."""
    safe = title.strip().rstrip(".")
    query = 'ti:"' + safe + '"'
    url = f"{ARXIV_API}?{urllib.parse.urlencode({'search_query': query, 'max_results': 1})}"
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            xml = resp.read().decode("utf-8")
    except Exception as e:
        print(f"    arxiv err: {e}")
        return None
    root = ET.fromstring(xml)
    entry = root.find(f"{ATOM}entry")
    if entry is None:
        return None
    arx_title = (entry.findtext(f"{ATOM}title") or "").strip()
    if SequenceMatcher(None, normalize(title), normalize(arx_title)).ratio() < 0.85:
        return None
    arx_id = (entry.findtext(f"{ATOM}id") or "").strip()
    # http://arxiv.org/abs/2511.23192v2 → http://arxiv.org/pdf/2511.23192v2.pdf
    return arx_id.replace("/abs/", "/pdf/") + ".pdf"


def scihub_pdf(doi, session):
    """Sci-Hub fallback. Returns PDF URL on success; rotates mirrors on failure."""
    if not doi:
        return None
    headers = {
        "User-Agent": BROWSER_UA,
        "Accept": "text/html,application/xhtml+xml,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    pdf_re = re.compile(
        r'(?:<embed[^>]+src="([^"]+)"[^>]+type="application/pdf"|'
        r'<iframe[^>]+id="pdf"[^>]+src="([^"]+)"|'
        r'location\.href\s*=\s*["\']([^"\']+\.pdf[^"\']*)["\'])',
        re.IGNORECASE,
    )
    for mirror in SCIHUB_MIRRORS:
        try:
            r = session.get(f"{mirror}/{urllib.parse.quote(doi)}", headers=headers, timeout=25, allow_redirects=True)
            if r.status_code != 200 or "article not found" in r.text.lower()[:5000]:
                continue
            m = pdf_re.search(r.text)
            if not m:
                continue
            pdf = next(g for g in m.groups() if g)
            if pdf.startswith("//"):
                pdf = "https:" + pdf
            elif pdf.startswith("/"):
                pdf = mirror + pdf
            # strip URL fragment (#page=N) — sometimes appended
            pdf = pdf.split("#")[0]
            return pdf
        except Exception as e:
            print(f"    scihub {mirror}: {e}")
            continue
    return None


def warm_cookies(doi, session):
    """Visit doi.org/<DOI> with browser headers. Lands on publisher article page,
    setting any cookies the publisher uses to gate their PDF endpoint (notably MDPI,
    Hindawi, Frontiers, Wiley)."""
    if not doi:
        return None
    try:
        r = session.get(
            f"https://doi.org/{urllib.parse.quote(doi)}",
            headers={
                "User-Agent": BROWSER_UA,
                "Accept": "text/html,application/xhtml+xml,*/*",
                "Accept-Language": "en-US,en;q=0.9",
            },
            timeout=20,
            allow_redirects=True,
        )
        return r.url  # final landing URL (use as Referer for the PDF fetch)
    except Exception:
        return None


def download_pdf(url, dest, session, referer=None):
    """Download to dest. Returns True on success."""
    try:
        r = session.get(
            url,
            headers={
                "User-Agent": BROWSER_UA,
                "Accept": "application/pdf,application/octet-stream,*/*",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": referer or "https://scholar.google.com/",
            },
            timeout=60,
            stream=True,
            allow_redirects=True,
        )
        r.raise_for_status()
        ct = r.headers.get("Content-Type", "").lower()
        if "pdf" not in ct and "octet-stream" not in ct:
            # Some publishers redirect to HTML interstitials
            print(f"    not a PDF (content-type={ct})")
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=65536):
                if chunk:
                    f.write(chunk)
        size_kb = dest.stat().st_size // 1024
        if size_kb < 10:
            print(f"    suspiciously small file ({size_kb}kb), discarding")
            dest.unlink(missing_ok=True)
            return False
        print(f"    ✓ {size_kb}kb")
        return True
    except Exception as e:
        print(f"    download err: {e}")
        dest.unlink(missing_ok=True)
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", default="consensus", help="Filter by source (default: consensus)")
    ap.add_argument("--limit", type=int, default=None, help="Process at most N papers")
    ap.add_argument("--retry-failed", action="store_true", help="Retry papers that previously had no PDF")
    args = ap.parse_args()

    PAPERS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(VAULT_DB)
    conn.row_factory = sqlite3.Row
    ensure_pdf_path_column(conn)

    where = "source = ?"
    params = [args.source]
    if not args.retry_failed:
        where += " AND (pdf_path IS NULL OR pdf_path = '')"
    rows = conn.execute(
        f"SELECT id, title FROM documents WHERE {where} ORDER BY id", params
    ).fetchall()
    if args.limit:
        rows = rows[: args.limit]

    print(f"Processing {len(rows)} papers from source={args.source}\n")

    session = requests.Session()
    by_source = {"unpaywall": 0, "openalex": 0, "arxiv": 0, "scihub": 0, "miss_doi": 0, "miss_oa": 0, "miss_dl": 0}

    for i, row in enumerate(rows, 1):
        doc_id = row["id"]
        title = row["title"]
        print(f"[{i:>3}/{len(rows)}] {title[:80]}")
        dest = PAPERS_DIR / f"{doc_id}.pdf"

        doi = resolve_doi(title, session)
        time.sleep(1)
        if not doi:
            print("    no DOI via crossref")
            by_source["miss_doi"] += 1
            continue
        print(f"    doi: {doi}")

        # Try OA sources in order: Unpaywall → OpenAlex → arXiv
        pdf_url = unpaywall_pdf(doi, session)
        time.sleep(1)
        source = "unpaywall" if pdf_url else None

        if not pdf_url:
            pdf_url = openalex_pdf(doi, session)
            time.sleep(1)
            source = "openalex" if pdf_url else None

        if not pdf_url:
            arx = arxiv_pdf(title)
            time.sleep(3.1)
            if arx:
                pdf_url = arx
                source = "arxiv"

        if not pdf_url:
            sh = scihub_pdf(doi, session)
            time.sleep(2)
            if sh:
                pdf_url = sh
                source = "scihub"

        if not pdf_url:
            print("    no PDF found anywhere")
            by_source["miss_oa"] += 1
            continue

        print(f"    via {source}: {pdf_url[:90]}")
        landing = warm_cookies(doi, session)
        time.sleep(0.5)
        if download_pdf(pdf_url, dest, session, referer=landing):
            conn.execute(
                "UPDATE documents SET pdf_path = ? WHERE id = ?",
                (str(dest), doc_id),
            )
            conn.commit()
            by_source[source] += 1
        else:
            by_source["miss_dl"] += 1

    conn.close()

    total = sum(v for k, v in by_source.items() if not k.startswith("miss"))
    print(f"\n=== {total} of {len(rows)} downloaded ===")
    for k, v in by_source.items():
        print(f"  {k:12s} {v}")


if __name__ == "__main__":
    main()
