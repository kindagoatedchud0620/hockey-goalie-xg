"""W4-I1 (D97): number audit. Every number in the write-ups traces to a file under reports/ (or docs/DECISIONS.md).

How a source marker works: an HTML comment inside the paragraph, list item or table that holds the number:
    <!-- src: reports/report.md -->            (one or more files, comma separated)
A table takes the marker of the paragraph just above it. Headings each need their own marker if they have a number.
The check: every number in a marked block must appear (as a number, or as the season text 2025-26) in one of the cited files.
Numbers that cannot be traced exactly are listed in EXCEPTIONS with a reason. Nothing else is allowed through.
Limit: this checks that the number appears in the cited file, not that it means the same thing there. A number can pass by
coincidence (for example, "30 shots" in a made-up example matches the "-30" bound in the report). Read the sources too.

Not checked: number words ("five", "three"), dates in links and URLs, image file names, code blocks.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MARK = re.compile(r"<!--\s*src:\s*(.*?)\s*-->")
SEASON = re.compile(r"\b\d{4}-\d{2}\b")
NUM = re.compile(r"(?<![\w.])[+\-−]?\d[\d,]*(?:\.\d+)?")
TOL = 1e-9

# (write-up path, number) -> reason. The only numbers allowed through without an exact match in the cited file.
EXCEPTIONS = {
    ("posts/01-leafs-goaltending.md", 389000.0): "title rounds 389,191 shots (reports/report.md section 2)",
    ("posts/01-leafs-goaltending.md", 39.0): "rounds the 2025 shot-volume piece, 38.8 goals, in reports/team_split_leafs.csv",
    ("posts/01-leafs-goaltending.md", 99.0): "a bound: 'more than 99%'; the report shows 99.8% and 99.5% (report section 9)",
    ("talk/talk.md", 99.0): "a bound: 'more than 99%'; the report shows 99.8% and 99.5% (report section 9)",
}


def writeup_files():
    """The case study, plus every write-up that is committed. Drafts that are not in git yet are audited once they are
    committed (so another engineer's unfinished draft does not turn the suite red before it is ready)."""
    import subprocess
    files = [ROOT / "docs" / "case_study.md"]
    try:
        tracked = subprocess.run(["git", "ls-files", "posts", "talk", "paper"], cwd=ROOT, capture_output=True, text=True,
                                 check=True).stdout.split()
    except (subprocess.CalledProcessError, FileNotFoundError):
        tracked = []
    files += [ROOT / t for t in tracked if t.endswith(".md")]
    return [f for f in dict.fromkeys(files) if f.exists()]


def blocks(text: str):
    """Paragraphs, list items, headings and tables, as separate blocks. Code fences are skipped."""
    out, cur, in_code = [], [], False

    def flush():
        if cur:
            out.append("\n".join(cur))
            cur.clear()

    for line in text.splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            flush()
            continue
        if in_code:
            continue
        if not s:
            flush()
            continue
        if s.startswith("#"):
            flush()
            out.append(line)
            continue
        is_table = s.startswith("|")
        prev_table = bool(cur) and cur[-1].strip().startswith("|")
        if re.match(r"^\s*(?:[-*]|\d+\.)\s+", line):
            flush()
        elif is_table != prev_table:
            flush()
        cur.append(line)
    flush()
    return out


def clean(block: str) -> str:
    t = MARK.sub(" ", block)
    t = re.sub(r"<!--.*?-->", " ", t, flags=re.S)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)        # images
    t = re.sub(r"\]\([^)]*\)", "]", t)                 # link targets
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"^\s*#+\s*", "", t, flags=re.M)        # heading marks
    t = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", t, flags=re.M)   # list markers
    t = re.sub(r"^\s*\|?[-: |]+\|?\s*$", "", t, flags=re.M)   # table separator row
    return t


def numbers_in(text: str) -> set:
    vals = set()
    for m in NUM.findall(text):
        vals.add(round(float(m.replace(",", "").replace("−", "-").lstrip("+")), 9))
    return vals


def _tables_inherit(bl):
    """For each block, the marker it uses: its own, or (for a table) the paragraph just above it."""
    marks = []
    for i, b in enumerate(bl):
        own = [p.strip() for m in MARK.findall(b) for p in m.split(",") if p.strip()]
        is_table = b.strip().startswith("|")
        if not own and is_table and i and not bl[i - 1].strip().startswith("|"):
            own = [p.strip() for m in MARK.findall(bl[i - 1]) for p in m.split(",") if p.strip()]
        marks.append(own)
    return marks


def audit_text(text: str, rel: str, root: Path = ROOT) -> list:
    """Returns a list of problems (empty when every number is sourced)."""
    problems = []
    bl = blocks(text)
    marks = _tables_inherit(bl)
    for b, own in zip(bl, marks):
        body = clean(b)
        seasons = SEASON.findall(body)
        nums = numbers_in(SEASON.sub(" ", body))
        if not seasons and not nums:
            continue
        shown = " ".join(b.split())[:90]
        if not own:
            problems.append(f"{rel}: numbers with no source marker: {shown!r}")
            continue
        src_text, src_nums = "", set()
        for p in own:
            f = root / p
            if not f.exists():
                problems.append(f"{rel}: marker points to a missing file {p}")
                continue
            t = f.read_text(errors="replace")
            src_text += t
            src_nums |= numbers_in(t)
        for s in seasons:
            if s not in src_text:
                problems.append(f"{rel}: season {s} not in {', '.join(own)}: {shown!r}")
        for v in nums:
            if v in src_nums or any(abs(v - x) < TOL for x in src_nums):
                continue
            if (rel, v) in EXCEPTIONS:
                continue
            problems.append(f"{rel}: number {v:g} not found in {', '.join(own)}: {shown!r}")
    return problems


def test_every_number_in_every_writeup_has_a_source_that_contains_it():
    files = writeup_files()
    if not files:
        pytest.skip("no write-ups yet")
    problems = []
    for f in files:
        problems += audit_text(f.read_text(), str(f.relative_to(ROOT)))
    assert not problems, "unsourced numbers (add the source, or list it in EXCEPTIONS with a reason):\n" + "\n".join(problems)


def test_every_exception_is_still_needed_and_has_a_reason():
    for (rel, v), reason in EXCEPTIONS.items():
        assert reason.strip(), (rel, v)
        assert (ROOT / rel).exists(), f"exception for a missing write-up: {rel}"


def test_the_audit_catches_a_planted_unsourced_number_and_passes_a_sourced_one():
    bad = "The team gave up 9,999 shots this year. <!-- src: reports/report.md -->\n"
    good = "The team gave up 2,638 shots in 2025-26. <!-- src: reports/report.md -->\n"
    assert audit_text(bad, "planted.md"), "a made-up number must be caught"
    assert audit_text(good, "planted.md") == [], "a number that is in the report must pass"


def test_a_number_with_no_marker_is_caught():
    assert audit_text("The team gave up 2,638 shots.\n", "planted.md")


def test_a_marker_to_a_missing_file_is_caught():
    assert audit_text("The team gave up 2,638 shots. <!-- src: reports/does_not_exist.md -->\n", "planted.md")
