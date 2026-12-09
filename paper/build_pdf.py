"""W4-B1: paper/paper.md -> paper/paper.pdf with free tools only: the `markdown` package makes HTML, headless Chrome prints it to PDF.

  python paper/build_pdf.py [--author "Full Name"]

`--author` replaces the {{AUTHOR}} placeholder in the PDF only (the .md keeps the placeholder). The HTML is written next to the paper so the
figure paths (../reports/...) resolve. Needs Google Chrome (macOS default path, or set CHROME). Tooling only: `pip install markdown`.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
CSS = """
@page { size: A4; margin: 20mm 18mm; }
body { font-family: Georgia, 'Times New Roman', serif; font-size: 10.5pt; line-height: 1.42; color: #111; }
h1 { font-size: 17pt; line-height: 1.2; margin-bottom: 4pt; } h2 { font-size: 13pt; margin-top: 16pt; border-bottom: 1px solid #ccc; padding-bottom: 2pt; }
table { border-collapse: collapse; margin: 8pt 0; font-size: 9pt; width: 100%; } th, td { border: 1px solid #bbb; padding: 3pt 5pt; text-align: left; }
th { background: #f0f0f0; } img { max-width: 88%; display: block; margin: 8pt auto; } code { font-size: 9pt; background: #f4f4f4; padding: 0 2px; }
tr, img { page-break-inside: avoid; }
"""


def build(author=None, md=HERE / "paper.md", out=HERE / "paper.pdf"):
    text = md.read_text()
    if author:
        text = text.replace("{{AUTHOR}}", author)
    body = markdown.markdown(text, extensions=["tables", "fenced_code"])
    html = HERE / "_paper_build.html"
    html.write_text(f"<!doctype html><html><head><meta charset='utf-8'><title>paper</title><style>{CSS}</style></head><body>{body}</body></html>")
    cmd = [CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={out}", html.as_uri()]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    html.unlink()
    if not out.exists():
        sys.exit(f"PDF not written: {r.stderr[-500:]}")
    print(f"wrote {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--author", default=None)
    build(ap.parse_args().author)
