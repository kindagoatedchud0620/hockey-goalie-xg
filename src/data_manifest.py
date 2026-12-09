"""W2-A2: a checksum list of every file under data/ (data/ itself is not in git), kept in git as docs/data_manifest.txt.

  python src/data_manifest.py --write    after a download or a rebuild you meant to do: rewrites the list
  python src/data_manifest.py            checks data/ against the list; exit code 1 if anything differs

Line format: SHA-256, size in bytes, file date (UTC, YYYY-MM-DD), path under data/, separated by two spaces. Sorted by path, no
time stamp in the file, so writing it twice on the same data gives the same bytes. The check FAILS on a changed hash or size, a
missing file or an extra file. A different file DATE alone is only reported (copying or restoring files changes dates).
Not listed: .DS_Store and unfinished downloads (*.tmp). Rebuilt files (the parquets) can change when a pipeline is rerun: that is
exactly what this is for, and the person who rebuilt on purpose runs --write.
"""
import argparse
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MANIFEST = ROOT / "docs" / "data_manifest.txt"
HEADER = ["# data/ checksum list (src/data_manifest.py). Columns: SHA-256, size in bytes, file date (UTC), path under data/."]


def listed_files(data: Path):
    return sorted(p for p in data.rglob("*") if p.is_file() and p.name != ".DS_Store" and p.suffix != ".tmp")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan(data: Path = DATA) -> dict[str, tuple[str, int, str]]:
    out = {}
    for p in listed_files(data):
        st = p.stat()
        out[p.relative_to(data).as_posix()] = (sha256(p), st.st_size, datetime.fromtimestamp(st.st_mtime, timezone.utc).strftime("%Y-%m-%d"))
    return out


def write(data: Path = DATA, manifest: Path = MANIFEST) -> int:
    rows = scan(data)
    manifest.write_text("\n".join(HEADER + [f"{h}  {n}  {d}  {path}" for path, (h, n, d) in sorted(rows.items())]) + "\n")
    return len(rows)


def read(manifest: Path = MANIFEST) -> dict[str, tuple[str, int, str]]:
    out = {}
    for line in manifest.read_text().splitlines():
        if line and not line.startswith("#"):
            h, n, d, path = line.split("  ", 3)
            out[path] = (h, int(n), d)
    return out


def check(data: Path = DATA, manifest: Path = MANIFEST) -> dict[str, list[str]]:
    """Compare data/ with the list. Keys: changed, missing, extra (these fail) and date_only (information)."""
    want, have = read(manifest), scan(data)
    return {"changed": sorted(p for p in want.keys() & have.keys() if want[p][:2] != have[p][:2]),
            "missing": sorted(want.keys() - have.keys()), "extra": sorted(have.keys() - want.keys()),
            "date_only": sorted(p for p in want.keys() & have.keys() if want[p][:2] == have[p][:2] and want[p][2] != have[p][2])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    if a.write:
        print(f"Wrote {MANIFEST}: {write():,} files")
        return 0
    res = check()
    for kind in ("changed", "missing", "extra", "date_only"):
        if res[kind]:
            print(f"{kind.upper()} ({len(res[kind])}):" + "".join(f"\n  {p}" for p in res[kind][:20]) + (f"\n  ... and {len(res[kind]) - 20} more" if len(res[kind]) > 20 else ""))
    bad = len(res["changed"]) + len(res["missing"]) + len(res["extra"])
    print(f"data/ matches the list" if not bad else f"data/ does NOT match the list: {bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
