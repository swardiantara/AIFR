"""Archive provider documents for the documentary audit (Part 3).

Standard library only. Generic User-Agent, no personal data in any request.

Subcommands (run from the project root):
  queue    Archive every row of data/collection_queue.csv that is not yet in
           data/documents.csv:  python -I scripts/archive_doc.py queue
  manual   Register a manually saved file (for pages that need a browser):
           python -I scripts/archive_doc.py manual --platform chatgpt --tier consumer
             --doc-type privacy_policy --url URL --file path/to/saved.html [--lang en]
  wayback  Request a Wayback snapshot for rows with an empty wayback_url, then
           record the snapshot URL:  python -I scripts/archive_doc.py wayback

Each archived document is stored as sources/docs/<platform>/<slug>_<YYYYMMDD>.<ext>,
hashed with SHA-256 before anything else touches it, and logged in data/documents.csv.
A plain-text extract (<same name>.txt) is written next to it for coding; the
original file is the evidence, the extract is derived.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_CSV = ROOT / "data" / "documents.csv"
QUEUE_CSV = ROOT / "data" / "collection_queue.csv"
DOCS_DIR = ROOT / "sources" / "docs"
UA = "aifr-audit-research/0.1"
BROWSER_UA = "Mozilla/5.0 (compatible; aifr-audit-research/0.1)"
FIELDS = ["doc_id", "platform", "tier", "doc_type", "url", "title", "access_date",
          "sha256", "wayback_url", "language", "local_path", "notes"]
THIN_TEXT = 1500  # characters; below this the page is probably a JavaScript shell


def today() -> str:
    return dt.date.today().isoformat()


def fetch(url: str, timeout: int = 60) -> tuple[bytes, str]:
    last = None
    for ua in (BROWSER_UA, UA):
        req = urllib.request.Request(url, headers={
            "User-Agent": ua,
            "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.8,zh-CN;q=0.6",
        })
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(), r.headers.get("Content-Type", "")
        except Exception as e:  # noqa: BLE001 - report and try the next UA
            last = e
    # Some hosts refuse Python's TLS client; fall back to curl (same generic UA).
    curl = shutil.which("curl")
    if curl:
        r = subprocess.run([curl, "-sSL", "--ssl-no-revoke", "--compressed", "-m", str(timeout),
                            "-A", BROWSER_UA, "-w", "\n%{http_code}|%{content_type}", url],
                           capture_output=True)
        body, _, tail = r.stdout.rpartition(b"\n")
        code, _, ctype = tail.decode(errors="replace").partition("|")
        if r.returncode == 0 and code.startswith("2") and body:
            return body, ctype
        last = f"{last}; curl: HTTP {code or r.returncode}"
    raise RuntimeError(f"fetch failed: {last}")


def html_to_text(raw: bytes) -> tuple[str, str]:
    t = raw.decode("utf-8", errors="replace")
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    title = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip() if m else ""
    t = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", t)
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h[1-6]|tr|section|article)>", "\n", t)
    t = html.unescape(re.sub(r"(?s)<[^>]+>", " ", t))
    t = "\n".join(re.sub(r"[ \t ]+", " ", ln).strip() for ln in t.splitlines())
    return title, re.sub(r"\n{3,}", "\n\n", t).strip()


def pdf_to_text(path: Path) -> str:
    exe = shutil.which("pdftotext")
    if exe:
        r = subprocess.run([exe, "-layout", "-enc", "UTF-8", str(path), "-"], capture_output=True)
        if r.returncode == 0:
            return r.stdout.decode("utf-8", errors="replace")
    try:
        import pypdf  # optional
        return "\n".join((p.extract_text() or "") for p in pypdf.PdfReader(str(path)).pages)
    except Exception:  # noqa: BLE001
        return ""


def load_docs() -> list[dict]:
    if not DOCS_CSV.exists():
        return []
    with DOCS_CSV.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_docs(rows: list[dict]) -> None:
    with DOCS_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def next_id(rows: list[dict], platform: str) -> str:
    # max + 1, never a count: IDs of removed rows are never reused
    nums = [int(r["doc_id"].rsplit("-", 1)[1]) for r in rows if r["platform"] == platform]
    return f"{platform}-{max(nums, default=0) + 1:02d}"


def store(platform: str, slug: str, raw: bytes, ctype: str) -> tuple[Path, str, str, str]:
    ext = "pdf" if ("pdf" in ctype or raw[:5] == b"%PDF-") else "html"
    d = DOCS_DIR / platform
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{slug}_{dt.date.today():%Y%m%d}.{ext}"
    path.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()
    if ext == "pdf":
        title, text = "", pdf_to_text(path)
    else:
        title, text = html_to_text(raw)
    path.with_suffix(path.suffix + ".txt").write_text(text, encoding="utf-8")
    note = "" if len(text) >= THIN_TEXT else f"THIN TEXT ({len(text)} chars): likely JavaScript-rendered; save manually"
    return path, sha, title, note


def add_row(rows, platform, tier, doc_type, url, lang, path, sha, title, note) -> dict:
    row = {"doc_id": next_id(rows, platform), "platform": platform, "tier": tier,
           "doc_type": doc_type, "url": url, "title": title, "access_date": today(),
           "sha256": sha, "wayback_url": "", "language": lang,
           "local_path": path.relative_to(ROOT).as_posix(), "notes": note}
    rows.append(row)
    return row


def cmd_queue(_args) -> None:
    rows = load_docs()
    done = {(r["platform"], r["tier"], r["url"]) for r in rows}
    with QUEUE_CSV.open(encoding="utf-8", newline="") as f:
        queue = list(csv.DictReader(f))
    for q in queue:
        key = (q["platform"], q["tier"], q["url"])
        if key in done or not q["url"].strip():
            continue
        if q.get("method") == "manual":  # needs a browser; see notes/manual_save.md
            print(f"SKIP  {q['platform']:<11} {q['slug']:<28} manual save required")
            continue
        try:
            raw, ctype = fetch(q["url"])
        except RuntimeError as e:
            print(f"FAIL  {q['platform']:<11} {q['slug']:<28} {e}")
            continue
        path, sha, title, note = store(q["platform"], q["slug"], raw, ctype)
        r = add_row(rows, q["platform"], q["tier"], q["doc_type"], q["url"],
                    q.get("language", ""), path, sha, title, note)
        write_docs(rows)  # write after each document, so a crash loses nothing
        print(f"OK    {r['doc_id']:<14} {q['slug']:<28} {len(raw):>8} B  {note}")


def cmd_manual(a) -> None:
    rows = load_docs()
    src = Path(a.file)
    raw = src.read_bytes()
    path, sha, title, note = store(a.platform, a.slug or a.doc_type, raw,
                                   "pdf" if src.suffix.lower() == ".pdf" else "html")
    note = ("manually saved from browser; " + note).strip("; ")
    r = add_row(rows, a.platform, a.tier, a.doc_type, a.url, a.lang, path, sha, title, note)
    write_docs(rows)
    print(f"OK    {r['doc_id']}  {path.relative_to(ROOT)}  sha256={sha[:16]}...")


def cmd_wayback(_args) -> None:
    rows = load_docs()
    for r in rows:
        if r["wayback_url"]:
            continue
        try:
            fetch("https://web.archive.org/save/" + r["url"], timeout=120)
        except RuntimeError:
            pass  # the save may still have been queued; the lookup below decides
        time.sleep(5)
        q = ("https://archive.org/wayback/available?url="
             + urllib.parse.quote(r["url"], safe="") + "&timestamp="
             + r["access_date"].replace("-", ""))
        try:
            snap = json.loads(fetch(q, timeout=30)[0]).get("archived_snapshots", {}).get("closest", {})
        except Exception:  # noqa: BLE001
            snap = {}
        if snap.get("available"):
            r["wayback_url"] = snap["url"]
            write_docs(rows)
        print(f"{r['doc_id']:<14} {r['wayback_url'] or 'NO SNAPSHOT'}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("queue")
    m = sub.add_parser("manual")
    for opt in ("--platform", "--tier", "--doc-type", "--url", "--file"):
        m.add_argument(opt, required=True)
    m.add_argument("--slug", default="")
    m.add_argument("--lang", default="en")
    sub.add_parser("wayback")
    a = p.parse_args()
    {"queue": cmd_queue, "manual": cmd_manual, "wayback": cmd_wayback}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
