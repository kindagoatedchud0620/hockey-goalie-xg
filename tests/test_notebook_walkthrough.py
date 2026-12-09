"""W4-A1: the walkthrough notebook is valid, its code compiles, and it writes no data files. (Running it needs the live NHL API: done by hand.)"""
import json
import re
from pathlib import Path

NB = Path(__file__).resolve().parent.parent / "notebooks" / "xg_walkthrough.ipynb"


def code_cells():
    return ["".join(c["source"]) for c in json.loads(NB.read_text())["cells"] if c["cell_type"] == "code"]


def test_code_compiles():
    for src in code_cells():
        compile(re.sub(r"^%.*$", "", src, flags=re.M), "cell", "exec")


def test_writes_no_files_and_no_goalie_feature():
    joined = "\n".join(code_cells())
    assert not re.search(r"to_parquet|to_csv|write_text|open\(|savefig", joined)
    assert "goalie_id" not in joined
