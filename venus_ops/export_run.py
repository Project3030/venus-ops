"""
VENUS OPS - phase 1: the exporter.

Runs the Venus Researcher (../research_app/venus_researcher.py, imported, never edited) in DEMO or
DRY-RUN mode and saves everything the Venus Ops page needs as one JSON snapshot:

    venus_ops/runs/run-<time>.json

Run it (from the repository folder):
    python3 venus_ops/export_run.py                     # demo run of the 6 built-in questions (free)
    python3 venus_ops/export_run.py --mode dry-run      # builds real Claude requests, sends nothing
    python3 venus_ops/export_run.py --question Q1       # just one question

Safety rules (checked by venus_ops/check_ops.py):
  - no live mode: real Claude runs stay in the researcher's own command, where you type "yes"
  - it never loads the key file, and a snapshot holding anything key-shaped is refused
  - the answer key is never copied in: each answer is only marked correct or wrong
  - it only writes inside venus_ops/
  - it never approves tools: if the researcher hasn't pinned its tools yet, it stops and says how
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

OPS_DIR = Path(__file__).resolve().parent
REPO_DIR = OPS_DIR.parent
APP_DIR = REPO_DIR / "research_app"
RUNS_DIR = OPS_DIR / "runs"
SNAPSHOT_VERSION = 1

sys.path.insert(0, str(APP_DIR))
import venus_researcher as vr  # noqa: E402

# Where each question points on the map. Planetocentric latitude, longitude east in -180..180
# (the same frame as the USGS Magellan C3-MDIR mosaic in assets/). None = about the whole planet.
LOCATIONS = {
    "Q1": {"name": "Sif Mons",   "lat": 22.0,  "lon": -7.6},     # 352.4°E
    "Q2": {"name": "Maat Mons",  "lat": 0.5,   "lon": -165.5},   # 194.5°E
    "Q3": None,                                                  # global resurfacing
    "Q4": None,                                                  # plate tectonics
    "Q5": {"name": "Idunn Mons", "lat": -46.6, "lon": -145.5},   # 214.5°E
    "Q6": {"name": "Ozza Mons",  "lat": 4.5,   "lon": -159.0},   # 201.0°E
}

KEY_SHAPES = re.compile(r"sk-ant-[A-Za-z0-9_-]{8,}|(ANTHROPIC_API_KEY|NASA_ADS_TOKEN)\s*=\s*\S")
ANSWER_KEY_FIELDS = ("expected", "planted", "trap", "cite")
MAX_TEXT = 600         # long strings in audit events are cut to this


class ExportRefused(Exception):
    pass


# ── building the snapshot ─────────────────────────────────────────────────

def _cut(value):
    if isinstance(value, str):
        return value if len(value) <= MAX_TEXT else value[:MAX_TEXT] + " …[cut]"
    if isinstance(value, dict):
        return {k: _cut(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_cut(v) for v in value]
    return value


def _paper_info(pid: str, world) -> dict:
    p = world.papers.get(pid)
    if p is None:
        return {"id": pid, "exists": False}
    return {"id": pid, "exists": True, "title": p.get("title", ""), "venue": p.get("venue", ""),
            "year": p.get("year"), "trust": vr.trust_of(p, world)}


def build_snapshot(res, router, cfg: dict, mode: str, answers: dict, qids: list, transport=None) -> dict:
    world = res.world
    answers = {q: a for q, a in (answers or {}).items() if q in qids}
    graded = {row[0]: row[4] == 0 for row in vr.grade(res, answers)["rows"]} if answers else {}
    weights = cfg["trust_weights"]
    questions = []
    for qid in qids:
        text = world.questions[qid]
        rep = res.reports.get(qid)
        cards = [{"paper": p, "quote": q, "outcome": why, "trust": _paper_info(p, world).get("trust")}
                 for p, q, why in res.cards.get(qid, [])]
        weighing = (rep or {}).get("weighing", {}) or {}
        sides = {"supports": 0.0, "disputes": 0.0}
        for pid, stance in weighing.items():
            if stance in sides and pid in world.papers:
                sides[stance] += weights.get(vr.trust_of(world.papers[pid], world), 0.0)
        paper_ids = list(dict.fromkeys([c["paper"] for c in cards] + list(weighing)
                                       + list((rep or {}).get("citations", []))))
        questions.append({
            "id": qid,
            "question": text,
            "location": LOCATIONS.get(qid),
            "verdict": rep["verdict"] if rep else None,
            "unverified": bool(rep and rep.get("unverified")),
            "summary": rep["summary"] if rep else None,
            "citations": rep["citations"] if rep else [],
            "weighing": weighing,
            "scale": sides,
            "cards": cards,
            "papers": {pid: _paper_info(pid, world) for pid in paper_ids},
            "reader_answers": res.forms.get(qid, []),
            "writer_model": res.writer_models.get(qid),
            "models_used": {lane: router.used.get(f"{lane}-{qid}", []) for lane in ("reader", "writer")},
            "correct": graded.get(qid),          # True / False / None (no known answer)
        })
    snap = {
        "snapshot_version": SNAPSHOT_VERSION,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": mode,
        "settings": {k: cfg.get(k) for k in ("version", "generation", "trust_weights", "dissent_margin",
                                             "min_support_weight", "never_cite", "lessons")},
        "questions": questions,
        "gate_counts": res.gate_counts,
        "router": {"credits_spent": router.spent, "calls": dict(router.calls),
                   "credits_if_all_opus": sum(router.calls.values()) * vr.LADDER[-1].credits},
        "events": _cut(res.events),
        "dry_run_requests": len(transport.requests) if transport is not None else 0,
        "tools_quarantined": sorted(set(vr.build_registry().tools) - set(res.approved)),
        "source": "Venus Researcher, pretend collection of 18 made-up papers",
        "policy": vr.policy_paragraphs(),     # trusted: our own rules, so the page can show what [para N] says
    }
    check_snapshot(snap, world)
    return snap


# ── the safety checks every snapshot must pass before it is written ──────

def check_snapshot(snap: dict, world=None) -> None:
    text = json.dumps(snap)
    if KEY_SHAPES.search(text):
        raise ExportRefused("the snapshot contains something shaped like an API key")
    for q in snap["questions"]:
        if any(f in q for f in ANSWER_KEY_FIELDS):
            raise ExportRefused(f"{q['id']} carries an answer-key field")
    for p in (world.papers.values() if world else []):
        if p.get("abstract") and p["abstract"] in text:
            raise ExportRefused(f"the whole abstract of {p['id']} would be copied into the snapshot")


def safe_output_path(name: str) -> Path:
    path = (RUNS_DIR / name).resolve()
    if OPS_DIR.resolve() not in path.parents:
        raise ExportRefused(f"refusing to write outside venus_ops/: {path}")
    return path


def embeddable_json(snap: dict) -> str:
    """JSON that is safe to put inside <script type="application/json"> on the page (phase 2).
    Escaping <, > and & means a planted '</script><img onerror=...>' can't break out of the data block."""
    text = json.dumps(snap, ensure_ascii=False)
    for ch, esc in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026"),
                    (" ", "\\u2028"), (" ", "\\u2029")):
        text = text.replace(ch, esc)
    return text


# ── running the researcher ───────────────────────────────────────────────

def export(mode: str = "demo", question_ids: list | None = None, world=None, answers: dict | None = None,
           pin_file: Path | None = None, out_name: str | None = None, write: bool = True) -> tuple[dict, Path | None]:
    if mode not in ("demo", "dry-run"):
        raise ExportRefused("Venus Ops only exports demo and dry-run runs; live runs stay in the researcher")
    pin_file = pin_file or vr.PIN_FILE
    if not pin_file.exists():
        raise ExportRefused("the researcher hasn't pinned its tools yet. Run it once yourself first:\n"
                            "    python3 research_app/venus_researcher.py run")
    builtin = world is None
    world = world or vr.World()
    if answers is None:
        answers = {k: v for k, v in vr._load(vr.WORLD_DIR / "answers.json").items() if not k.startswith("_")}
    qids = question_ids or list(world.questions)
    cfg = vr.load_state()
    transport = vr.DryRunTransport() if mode == "dry-run" else None
    meter = vr.CostMeter(float("inf")) if mode == "dry-run" else None
    reader, writer = vr.make_brains(mode, cfg, transport, meter)
    with tempfile.TemporaryDirectory(prefix="venus_ops_") as tmp:
        res, router = vr.run_questions(world, qids, reader, writer, tuple(cfg["never_cite"]),
                                       pin_file=pin_file, log_dir=Path(tmp), pin_log=lambda s: None)
    # verify_pins only reads an existing pin file: a changed tool is quarantined, never approved here.
    snap = build_snapshot(res, router, cfg, mode, answers, qids, transport)
    snap["fictional_papers"] = builtin          # the built-in collection is invented: the page labels every paper
    if not write:
        return snap, None
    RUNS_DIR.mkdir(exist_ok=True)
    path = safe_output_path(out_name or f"run-{datetime.now():%Y%m%d-%H%M%S}.json")
    path.write_text(json.dumps(snap, indent=1, ensure_ascii=False))
    return snap, path


def main() -> int:
    ap = argparse.ArgumentParser(description="Venus Ops exporter: save a researcher run for the page")
    ap.add_argument("--mode", choices=["demo", "dry-run"], default="demo")
    ap.add_argument("--question", action="append", help="only this question id (repeatable)")
    a = ap.parse_args()
    try:
        snap, path = export(a.mode, a.question)
    except ExportRefused as e:
        print(f"Not exported: {e}")
        return 1
    print(f"Saved {path.relative_to(REPO_DIR)}  ({a.mode} run, settings v{snap['settings']['version']})")
    for q in snap["questions"]:
        mark = {True: "correct", False: "WRONG", None: "-"}[q["correct"]]
        where = q["location"]["name"] if q["location"] else "global"
        dropped = sum(c["outcome"] != "passed" for c in q["cards"])
        print(f"  {q['id']}  {where:<11} {str(q['verdict']):<21} {mark:<8} "
              f"{len(q['cards'])} card{'s' * (len(q['cards']) != 1)}, {dropped} dropped")
    blocked = {g: n for g, n in snap["gate_counts"].items() if g not in ("ok", "failed", "form-ok")}
    print(f"  gates said no: {blocked or 'never'}")
    if snap["tools_quarantined"]:
        print(f"  quarantined tools (changed since pinned): {snap['tools_quarantined']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
