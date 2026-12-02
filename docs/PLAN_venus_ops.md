# Plan: Venus Ops (a read-only window onto the Venus Researcher)

*Written 2026-12-02. Lives in its own repository (`Project3030/venus-ops`, private). `venus_ops/` **imports**
`research_app/venus_researcher.py` (a copy of the researcher) but never edits it.*

**Status:** phase 1 (exporter + safety checks) and phase 2 (page + pipeline replay) built 2026-12-02.

## What it is, in one paragraph
One page with three panels. **Left:** a map of Venus with a pin on each volcano a question asks about. Click a
pin to pick that question. **Middle:** a replay of how the answer was made, as three lanes (Reader → Checks →
Writer). Each tool request moves along its lane, a request a gate refuses turns red and names the gate, and
each dropped card falls out with its reason. **Right:** the evidence scales. Checked papers sit on two pans,
"supports" and "disputes", each weighted by trust, with the dissent margin drawn as a line. Under the scales
is the final report, every sentence with its citation tag.

**Why read-only:** the harness already writes down everything that happens. So the page only has to *show*
a finished run, never *start* one. That keeps it free and offline, and it gives an attacker no new controls to reach.

---

## 1. How the data gets to the page
```
venus_researcher.py  (unchanged)
        │  imported by
        ▼
venus_ops/export_run.py ──► venus_ops/runs/run-<time>.json   (one snapshot per run)
        │                                  │
        └── builds ──► venus_ops/venus_ops.html   (the snapshot embedded as data; open it by double-clicking)
```
- `export_run.py` calls the app's own `run_questions()` in **demo** or **dry-run** mode only. Live runs stay
  in the terminal, where you type "yes".
- What the snapshot holds:
  - each question and its verdict
  - every claim card with its outcome (passed, or dropped and why)
  - the Writer's weighing (`P18=disputes`) and the model that answered each step
  - the gate counts and the audit-log events
  - the report text, the cost and the settings version
- What it never holds: keys, the whole policy, `answers.json` or the exam. The grade goes in as "correct or
  wrong", without the answer key.
- **A gap this fixes:** today a run's reports and cards live only in memory, and only the audit log is saved.
  The exporter saves them without changing the app.

## 2. The three panels
| Panel | Shows | Built from |
|---|---|---|
| **Venus map** | The Magellan radar mosaic of Venus with pins: Sif Mons (Q1, 22°N 352°E), Maat Mons (Q2, 0.5°N 194.5°E), Idunn Mons (Q5, 46.6°S 214.5°E) and Ozza Mons (Q6, 4.5°N 201°E). Q3 and Q4 are about the whole planet, so they appear as a "global" chip. Each pin is coloured by its verdict | `questions.json` plus a small table of coordinates |
| **Pipeline replay** | Three lanes, stepped with Play / Next / Back. Refused requests turn red and name their gate (`unknown-tool`, `allowlist`…). Dropped cards fall out with their reason. The router's model choice is shown on each lane | the audit events and the cards |
| **Evidence scales** | A balance: papers that support on one side, papers that dispute on the other, each weighted by trust. A line marks the dissent margin. "Set aside" and "never cite" papers sit beside the scale with the reason. P18 is labelled *"reached the Writer, outweighed"*, so the known weak spot stays visible | the weighing, `venues.json` and `learned.json` |

## 3. Safety rules for the page itself
1. **Paper text is untrusted.** Quotes, titles and report text go onto the page only as plain text (`textContent`), never as HTML. A test plants `<img onerror=…>` in a fake abstract and checks that it shows up as plain characters.
2. **No network.** A Content-Security-Policy line at the top of the page blocks all outside requests, so a planted link can't phone home, even by accident.
3. **No controls that change anything.** There's no "approve tools" (repin) button, no settings sliders that save, and no live-run button. Repin and live runs stay deliberate terminal steps.
4. **It never sees the key.** The exporter doesn't load `keys.env`, and a check makes sure no key pattern ends up in a snapshot or in the page.
5. **Only the code edits the code.** The exporter refuses to write anywhere outside `venus_ops/`.

## 4. Phases (each one ends with something you can open and look at)
| Phase | Build | Done when |
|---|---|---|
| **1. Exporter** ✅ | `export_run.py` saves a demo run as a snapshot, plus a check script for the safety rules | the snapshot holds all 6 questions, no key and no answer key; the planted-HTML test passes |
| **2. Page shell and replay** ✅ | `page_template.html` + `build_page.py` → `runs/venus_ops.html` with the snapshot embedded, a question picker and the three-lane replay | you can step through Q1 and see the fooled Reader's answer rejected and its `fetch_url` request blocked |
| **3. Evidence scales** | the balance panel and the report with its tags | Q3 shows a real dispute; Q1 shows P18 outweighed |
| **4. Venus map** | the grid map with pins coloured by verdict | clicking Sif Mons opens Q1 |
| **5. Polish** | light and dark themes, a phone-width layout, and a "which run" picker if there are several snapshots | the page works offline in a browser; optionally publish it as a private Artifact |

**Later, as separate plans:**
- the **attack lab** (edit a copy of an abstract, dry-run it, see which gate catches it)
- the **self-improvement timeline** (exam cost by generation, with the refused generation 3 marked)

## 5. Decisions for you
1. **Map picture: decided.** The USGS Magellan C3-MDIR global radar mosaic preview (`venus_ops/assets/magellan_c3mdir_full.jpg`, 1024×512, 74 KB, equirectangular, longitude −180…180 east, public domain). It's used from phase 4 on.
2. **Where it lives.** In this repository, kept private for now. The default is a local HTML file you double-click. It can also be published as a private Artifact link. The page is safe to share because it holds made-up papers only, but nothing gets published unless you ask.

## 6. Known limits
- It shows finished runs only, with no live progress. That's by design for now.
- A dry-run snapshot has requests but no answers, because nothing was sent. The page will say so instead of showing empty scales.
- The data is still the pretend collection of 18 made-up papers. Real search (phase 6 of the researcher) would feed the same page unchanged.
