import sys
from pathlib import Path
import pandas as pd
import pytest
sys.path.insert(0, "src"); sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
from fake_shots import make_fake_shots
import final_test


@pytest.fixture
def fake(tmp_path):
    p = tmp_path / "shots.parquet"; make_fake_shots(1500).to_parquet(p)
    (tmp_path / "reports").mkdir()
    return dict(path=str(p), report_dir=str(tmp_path / "reports"), oos_path=str(tmp_path / "oos.parquet"))


def test_rehearsal_never_loads_2025(fake, monkeypatch):
    def boom(*a, **k): raise AssertionError("rehearsal touched the final-test loader")
    monkeypatch.setattr(final_test, "load_FINAL_TEST_ONLY", boom)
    seen = []
    real = final_test.load_dev
    monkeypatch.setattr(final_test, "load_dev", lambda p: seen.append(real(p)) or seen[-1])
    final_test.run(True, fake["path"], fake["report_dir"], fake["oos_path"], expect_ece=None)
    assert 2025 not in set(seen[0].season)
    assert not (Path(fake["report_dir"]) / "final_test.txt").exists()  # rehearsal never arms the guard


def test_real_run_works_once_then_guard_stops_it(fake):
    cols = ["shot_id", "game_id", "season", "goalie_id", "defending_team_id", "is_goal",
            "p_logreg", "p_boost", "p_boost_cal", "recipe"]
    pd.DataFrame({c: [] for c in cols}).astype({"season": int}).to_parquet(fake["oos_path"])
    final_test.run(False, fake["path"], fake["report_dir"], fake["oos_path"])
    out = pd.read_parquet(fake["oos_path"])
    assert set(out.season) == {2025} and set(out.recipe) == {final_test.FINAL_RECIPE_NAME}
    assert (Path(fake["report_dir"]) / "final_test.txt").exists()
    with pytest.raises(SystemExit):  # second run refused
        final_test.run(False, fake["path"], fake["report_dir"], fake["oos_path"])
    assert len(pd.read_parquet(fake["oos_path"])) == len(out)  # nothing appended twice


def test_guard_blocks_before_any_data_is_loaded(fake, monkeypatch):
    (Path(fake["report_dir"]) / "final_test.txt").write_text("done")
    def boom(*a, **k): raise AssertionError("loaded 2025 despite guard")
    monkeypatch.setattr(final_test, "load_FINAL_TEST_ONLY", boom)
    with pytest.raises(SystemExit):
        final_test.run(False, fake["path"], fake["report_dir"], fake["oos_path"])


def test_pass_line_logic():
    df = make_fake_shots(5000).query("season == 2025").copy()
    lines, d17, d18 = final_test.pass_line(df, df["is_goal"].astype(float) * 0 + df["is_goal"].mean())
    assert isinstance(d17, bool) and isinstance(d18, bool)
    bad = final_test.pass_line(df, pd.Series(0.9, index=df.index))
    assert bad[1] is False and bad[2] is False


def test_cli_needs_exactly_one_mode(monkeypatch):
    import subprocess
    r = subprocess.run([sys.executable, "src/final_test.py"], capture_output=True, text=True)
    assert r.returncode != 0 and "exactly one" in r.stderr  # fails before loading any data


def _after_real_run(fake):
    """Fake real run, then simulate write_oos.py wiping the 2025 rows."""
    cols = ["shot_id", "game_id", "season", "goalie_id", "defending_team_id", "is_goal",
            "p_logreg", "p_boost", "p_boost_cal", "recipe"]
    pd.DataFrame({c: [] for c in cols}).astype({"season": int}).to_parquet(fake["oos_path"])
    final_test.run(False, fake["path"], fake["report_dir"], fake["oos_path"])
    full = pd.read_parquet(fake["oos_path"])
    full[full.season != 2025].to_parquet(fake["oos_path"], index=False)
    return full


def test_reproduce_match_restores_2025_and_leaves_guard_alone(fake):
    full = _after_real_run(fake)
    guard = Path(fake["report_dir"]) / "final_test.txt"
    before = guard.read_bytes()
    final_test.reproduce(fake["path"], fake["report_dir"], fake["oos_path"])
    out = pd.read_parquet(fake["oos_path"])
    assert guard.read_bytes() == before                      # guard untouched
    assert len(out) == len(full) and set(out.season) == {2025}
    pd.testing.assert_frame_equal(out.sort_values("shot_id").reset_index(drop=True),
                                  full.sort_values("shot_id").reset_index(drop=True))
    final_test.reproduce(fake["path"], fake["report_dir"], fake["oos_path"])  # repeat is safe, no duplicates
    assert len(pd.read_parquet(fake["oos_path"])) == len(full)


def test_reproduce_mismatch_stops_and_writes_nothing(fake):
    _after_real_run(fake)
    guard = Path(fake["report_dir"]) / "final_test.txt"
    lines = guard.read_text().splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith("p_boost_cal"))
    parts = lines[i].split(); parts[1] = "0.99999"; lines[i] = "  ".join(parts)  # tamper with the record
    guard.write_text("\n".join(lines) + "\n")
    before = Path(fake["oos_path"]).read_bytes()
    with pytest.raises(SystemExit) as e:
        final_test.reproduce(fake["path"], fake["report_dir"], fake["oos_path"])
    assert "do NOT match" in str(e.value)
    assert Path(fake["oos_path"]).read_bytes() == before     # nothing written


def test_reproduce_without_record_stops(fake):
    with pytest.raises(SystemExit):
        final_test.reproduce(fake["path"], fake["report_dir"], fake["oos_path"])
    assert not (Path(fake["report_dir"]) / "final_test.txt").exists()  # never creates the guard
