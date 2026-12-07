"""Download MoneyPuck's free shot files for seasons 2022, 2023, 2024 (V2, D39). Never the held-out season.

Benchmark only: MoneyPuck data is never training input. Terms (moneypuck.com/data.htm):
free for non-commercial use, and "clearly credit MoneyPuck.com" wherever the data is shown.
Only the files that page lists are fetched, one request each. Resumable.

Usage: python src/download_moneypuck.py
"""
import io
import zipfile
from pathlib import Path

import requests

SEASONS = (2022, 2023, 2024)  # file shots_2022.zip = the 2022-23 season = our season 2022
URL = "https://peter-tanner.com/moneypuck/downloads/shots_{season}.zip"
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "external" / "moneypuck"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for season in SEASONS:
        out = OUT_DIR / f"shots_{season}.csv"
        if out.exists():
            print(f"{season}: already on disk")
            continue
        resp = requests.get(URL.format(season=season), timeout=(5, 120),
                            headers={"User-Agent": "hockey-goalie-xg/0.1 (student project)"})
        resp.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(resp.content)) as z:
            name = next(n for n in z.namelist() if n.endswith(".csv"))
            out.write_bytes(z.read(name))  # read the bytes ourselves: never extract by archive path
        print(f"{season}: saved {out.name} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
