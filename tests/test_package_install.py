"""W4-A1: `pip install .` into a fresh venv gives an importable package whose names are the repo's own functions."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_pip_install_in_fresh_venv(tmp_path):
    venv = tmp_path / "v"
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    py = venv / "bin" / "python"
    # lend the numeric stack of the running environment (a .pth also works under `python -I`)
    site = subprocess.run([str(py), "-c", "import site;print(site.getsitepackages()[0])"], check=True, capture_output=True, text=True).stdout.strip()
    (Path(site) / "lend.pth").write_text("\n".join(p for p in sys.path if p.endswith("site-packages")))
    # --no-deps: the numeric stack comes from this environment; only the build tool (setuptools) needs the network
    r = subprocess.run([str(py), "-m", "pip", "install", "--no-deps", str(ROOT)], capture_output=True, text=True)
    if r.returncode and "setuptools" in r.stderr:
        pytest.skip("cannot fetch setuptools (offline)")
    assert r.returncode == 0, r.stderr[-800:]
    code = ("import hockey_xg, game_eval; assert hockey_xg.log_loss is game_eval.log_loss; "
            "assert hockey_xg.market_grade.paper_trade and hockey_xg.risk_lab.sharpe; "
            "print(round(hockey_xg.brier([1,0],[0.8,0.2]),3))")
    out = subprocess.run([str(py), "-I", "-c", code], check=True, capture_output=True, text=True, cwd=tmp_path)
    assert out.stdout.strip() == "0.04"
