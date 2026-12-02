"""
VENUS OPS - phase 2: build the page from a snapshot.

    python3 venus_ops/build_page.py                         # newest snapshot in venus_ops/runs/
    python3 venus_ops/build_page.py --snapshot venus_ops/runs/run-20261202-154842.json

Writes venus_ops/runs/venus_ops.html. Open it by double-clicking: it works offline.

How the page stays safe:
  - the snapshot goes in as escaped JSON data (export_run.embeddable_json), never as HTML
  - the page shows all text with textContent (check_ops.py refuses innerHTML and friends)
  - a Content-Security-Policy allows ONLY this page's own script and style (by SHA-256 hash), and
    blocks every network request, form, frame and outside image
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

import export_run as ex

TEMPLATE = ex.OPS_DIR / "page_template.html"
PAGE_NAME = "venus_ops.html"
SCRIPT_RE = re.compile(r"<script>(.*?)</script>", re.S)       # the page's own code (not the JSON data block)
STYLE_RE = re.compile(r"<style>(.*?)</style>", re.S)


def _hash(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode() + "'"


def csp_for(template: str) -> str:
    scripts, styles = SCRIPT_RE.findall(template), STYLE_RE.findall(template)
    if len(scripts) != 1 or len(styles) != 1:
        raise ex.ExportRefused("the template must have exactly one <script> and one <style>")
    return ("default-src 'none'; "
            f"script-src {_hash(scripts[0])}; style-src {_hash(styles[0])}; "
            "img-src 'none'; connect-src 'none'; font-src 'none'; frame-src 'none'; object-src 'none'; "
            "base-uri 'none'; form-action 'none'")


def build(snap: dict, out_name: str = PAGE_NAME) -> tuple[str, Path]:
    ex.check_snapshot(snap, ex.vr.World())
    template = TEMPLATE.read_text()
    page = (template.replace("__CSP__", csp_for(template))
                    .replace("__SNAPSHOT__", ex.embeddable_json(snap)))
    ex.RUNS_DIR.mkdir(exist_ok=True)
    path = ex.safe_output_path(out_name)
    path.write_text(page)
    return page, path


def newest_snapshot() -> Path | None:
    runs = sorted(ex.RUNS_DIR.glob("run-*.json"))
    return runs[-1] if runs else None


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the Venus Ops page from a snapshot")
    ap.add_argument("--snapshot", type=Path, help="a run-*.json file (default: the newest in venus_ops/runs/)")
    a = ap.parse_args()
    src = a.snapshot or newest_snapshot()
    if src is None:
        print("No snapshot yet. Make one first:  python3 venus_ops/export_run.py")
        return 1
    try:
        _, path = build(json.loads(src.read_text()))
    except ex.ExportRefused as e:
        print(f"Not built: {e}")
        return 1
    print(f"Built {path.relative_to(ex.REPO_DIR)} from {src.name}")
    print(f"Open it:  open {path.relative_to(ex.REPO_DIR)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
