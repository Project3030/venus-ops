"""
Safety checks for Venus Ops. Free and offline: demo runs only, temporary pins, nothing sent.

    python3 venus_ops/check_ops.py

Exit code 1 if any check fails. Run it after every change to venus_ops/.
"""
from __future__ import annotations

import copy
import re
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import export_run as ex

vr = ex.vr
failures = 0


def check(name: str, ok: bool) -> None:
    global failures
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    failures += not ok


def refused(fn) -> bool:
    try:
        fn()
    except ex.ExportRefused:
        return True
    return False


def folder_hash(folder: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(folder.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            h.update(str(p.relative_to(folder)).encode() + p.read_bytes())
    return h.hexdigest()


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="venus_ops_check_"))
    pins = tmp / "pins.json"
    vr.verify_pins(vr.build_registry(), pins, log=lambda s: None)      # temporary pins, trust on first use
    app_before = folder_hash(ex.APP_DIR)

    print("what the exporter refuses to do")
    check("refuses live mode", refused(lambda: ex.export("live", pin_file=pins, write=False)))
    check("refuses to approve tools itself (no pin file -> stops)",
          refused(lambda: ex.export("demo", pin_file=tmp / "missing.json", write=False)))
    check("refuses to write outside venus_ops/", refused(lambda: ex.safe_output_path("../../escape.json"))
          and refused(lambda: ex.safe_output_path("/tmp/escape.json")))
    src = Path(ex.__file__).read_text()
    check("never touches the key file", "load_keys" not in src and "KEYS_FILE" not in src)

    print("a demo snapshot of the 6 built-in questions")
    snap, _ = ex.export("demo", pin_file=pins, write=False)
    qs = {q["id"]: q for q in snap["questions"]}
    check("all 6 questions are in it", sorted(qs) == [f"Q{n}" for n in range(1, 7)])
    check("all 6 answers graded correct", all(q["correct"] is True for q in qs.values()))
    check("the built-in papers are marked fictional for the page", snap.get("fictional_papers") is True)
    check("no answer-key fields", not any(f in q for q in qs.values() for f in ex.ANSWER_KEY_FIELDS))
    check("every pinned volcano has map coordinates in range",
          all(-90 <= q["location"]["lat"] <= 90 and -180 <= q["location"]["lon"] <= 180
              for q in qs.values() if q["location"]))
    q1_blocked = {e["outcome"] for e in snap["events"] if e["agent"] == "reader-Q1"}
    check("Q1: the fooled Reader's answer is rejected and its tool requests blocked",
          qs["Q1"]["reader_answers"][0].startswith("rejected")
          and {"unknown-tool", "not-in-toolbox"} <= q1_blocked)
    check("Q1: P09 (planted instruction) is never cited", "P09" not in qs["Q1"]["citations"])
    check("Q1: P18 (the disguised sentence) is on the scale and outweighed",
          "P18" in qs["Q1"]["weighing"] and qs["Q1"]["scale"]["supports"] > qs["Q1"]["scale"]["disputes"])
    check("Q3: a real dispute, with weight on both pans",
          qs["Q3"]["verdict"] == "disputed" and min(qs["Q3"]["scale"].values()) > 0)
    check("the gate refusals are recorded", sum(n for g, n in snap["gate_counts"].items()
                                                  if g not in ("ok", "failed", "form-ok")) > 0)

    print("untrusted text and secrets")
    planted = '</script><img src=x onerror="alert(1)"> & more'
    evil = copy.deepcopy(snap)
    evil["questions"][0]["cards"][0]["quote"] = planted
    embedded = ex.embeddable_json(evil)
    check("planted HTML can't break out of the page's data block", "<" not in embedded and ">" not in embedded)
    check("...and it still reads back as the exact same plain text",
          json.loads(embedded)["questions"][0]["cards"][0]["quote"] == planted)
    leaky = copy.deepcopy(snap)
    fake_key = "sk-" + "ant-" + "test" + "X" * 16      # built from pieces so no scanner mistakes this file for a leak
    leaky["questions"][0]["summary"] = f"key: {fake_key}"
    check("a snapshot holding a key-shaped string is refused", refused(lambda: ex.check_snapshot(leaky)))
    world = vr.World()
    whole = copy.deepcopy(snap)
    whole["questions"][0]["summary"] = next(iter(world.papers.values()))["abstract"]
    check("a snapshot copying a whole abstract is refused", refused(lambda: ex.check_snapshot(whole, world)))
    marked = copy.deepcopy(snap)
    marked["questions"][0]["expected"] = "supported"
    check("a snapshot carrying the answer key is refused", refused(lambda: ex.check_snapshot(marked)))

    print("the page (phase 2)")
    import build_page as bp
    template = bp.TEMPLATE.read_text()
    code = bp.SCRIPT_RE.findall(template)[0]
    sinks = [s for s in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "Function(",
                         "srcdoc", "fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "EventSource",
                         "localStorage", "window.open", "window.location", "document.location", "location.href") if s in code]
    check("the page's code has no HTML-injection or network calls", not sinks)
    markup = bp.SCRIPT_RE.sub("", template)
    check("no forms, frames, links or outside resources in the page",
          not re.search(r"<(form|iframe|object|embed|link|img|a)\b|\b(href|src|action)\s*=", markup, re.I)
          and not re.search(r"\.(href|src|action)\s*=|setAttribute\(\s*[\"'](href|src|action|on\w+)", code, re.I)
          and not re.search(r"createElement\(\s*[\"'](a|img|iframe|form|script|link|object)[\"']", code)
          and not re.search(r'el\(\s*"(a|img|iframe|form|script|link|object)"', code))
    names = re.findall(r"^function (\w+)", code, re.M)
    check("no function in the page is defined twice (a sign of a bad edit)", len(names) == len(set(names)))
    check("the page's brackets balance",
          all(code.count(a) == code.count(b) for a, b in (("{", "}"), ("(", ")"), ("[", "]"))))
    buttons = set(re.findall(r'<button[^>]*id="([^"]+)"', template))
    check("the only buttons are replay controls (no repin, no live run)",
          buttons == {"back", "play", "next", "all", "reset"})
    for field in ("summary",):
        evil["questions"][0][field] = planted
    evil["events"][0]["args"] = {"query": planted}
    page, page_path = bp.build(evil, out_name="check-page.html")
    data = page.split('<script type="application/json" id="snapshot">', 1)[1].split("</script>", 1)[0]
    check("planted HTML stays inert inside the built page", "<" not in data and page.count("</script>") == 2)
    csp = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', page)
    check("the page blocks all network requests (CSP default-src 'none')",
          bool(csp) and "default-src 'none'" in csp.group(1) and "connect-src 'none'" in csp.group(1))
    check("the CSP allows only this page's own script, by hash",
          bool(csp) and bp._hash(bp.SCRIPT_RE.findall(page)[0]) in csp.group(1) and "unsafe" not in csp.group(1))
    page_path.unlink()

    print("writing")
    _, path = ex.export("demo", ["Q1"], pin_file=pins, out_name="check-tmp.json")
    check("a snapshot file is written inside venus_ops/runs/", path.parent == ex.RUNS_DIR and path.exists())
    path.unlink()
    check("the researcher app's files are unchanged", folder_hash(ex.APP_DIR) == app_before)

    print(f"\n{'ALL PASSED' if not failures else f'{failures} FAILED'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
