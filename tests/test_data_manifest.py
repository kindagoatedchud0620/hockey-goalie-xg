"""The data/ checksum list: a clean tree passes; a changed, missing or extra file fails; a date change alone only informs."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import data_manifest as dm  # noqa: E402


def tree(tmp_path):
    data = tmp_path / "data"
    (data / "raw").mkdir(parents=True)
    (data / "raw" / "a.json").write_text('{"a": 1}')
    (data / "processed").mkdir()
    (data / "processed" / "b.parquet").write_bytes(b"\x00\x01\x02")
    (data / ".DS_Store").write_bytes(b"junk")  # never listed
    (data / "raw" / "half.json.tmp").write_text("unfinished")  # never listed
    return data, tmp_path / "manifest.txt"


def test_a_written_list_checks_clean_and_is_the_same_bytes_when_written_again(tmp_path):
    data, m = tree(tmp_path)
    assert dm.write(data, m) == 2
    first = m.read_bytes()
    assert dm.write(data, m) == 2 and m.read_bytes() == first
    assert dm.check(data, m) == {"changed": [], "missing": [], "extra": [], "date_only": []}
    line = [x for x in m.read_text().splitlines() if x.endswith("raw/a.json")][0]
    sha, size, date, path = line.split("  ", 3)
    assert len(sha) == 64 and size == "8" and len(date) == 10 and path == "raw/a.json"


def test_changed_missing_and_extra_files_are_all_caught(tmp_path):
    data, m = tree(tmp_path)
    dm.write(data, m)
    (data / "raw" / "a.json").write_text('{"a": 2}')  # same size, different content: only the hash can tell
    (data / "processed" / "b.parquet").unlink()
    (data / "raw" / "new.json").write_text("{}")
    res = dm.check(data, m)
    assert res["changed"] == ["raw/a.json"] and res["missing"] == ["processed/b.parquet"] and res["extra"] == ["raw/new.json"]


def test_a_new_file_date_alone_does_not_fail(tmp_path):
    data, m = tree(tmp_path)
    dm.write(data, m)
    os.utime(data / "raw" / "a.json", (86400 * 365 * 30, 86400 * 365 * 30))  # an old date, same bytes
    res = dm.check(data, m)
    assert res["date_only"] == ["raw/a.json"] and not (res["changed"] or res["missing"] or res["extra"])
