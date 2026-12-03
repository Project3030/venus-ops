# Venus Researcher

A safety-first research harness in one file: [`venus_researcher.py`](venus_researcher.py).
It's built from the final versions of `../research_guard/` (phases 3–5), which stays as it was. The tests and the early
phases were left out, and so were the simulated outages and RAG.

> **Fictional papers:** the built-in collection (`world/corpus.json`) and the exam and training papers are invented
> for testing, authors included. Real journal names are used only to set trust levels. Don't cite them.

## How an answer is made
```
your question ──► READER (quarantined)  reads papers; can only hand on short exact quotes ("claim cards")
                     │
                     ▼
                 CHECKS (plain code)    each quote word for word? trusted venue? no text aimed at AI?
                     │
                     ▼
                 WRITER (never sees a paper)  weighs the checked quotes, writes an answer where
                                              EVERY sentence cites a paper or a policy paragraph
```
Around all of it: 8 gates on every tool request, tool + policy pinning, a web allowlist (ready for real search), an audit
log, a model router with a budget, a dollar cap for live runs, and fenced self-improvement of the Writer's weighing rules.

## Commands
```bash
cd /Users/kt/toy-harness/research_app
python3 venus_researcher.py run                        # the 6 built-in questions (demo mode, free)
python3 venus_researcher.py run --question Q1 -v       # one question, every step shown
python3 venus_researcher.py improve --reset --generations 3
python3 venus_researcher.py exam                       # score the current settings on the held-out exam
python3 venus_researcher.py ask "Is Maat Mons volcanically active?"   # dry run: shows requests + cost
python3 venus_researcher.py scan                       # 17 safety checks
python3 venus_researcher.py keys                       # is a key set? (never shows it)
```
Modes (`--mode`): **demo** (scripted stand-in brains, free), **dry-run** (builds the real requests, sends nothing),
**live** (real Claude; asks you first; stops at `--max-dollars`, default $0.50).

## Real papers (NASA ADS)
```bash
python3 venus_researcher.py fetch "Is there evidence of recent lava flows at Sif Mons?" --name sif
python3 venus_researcher.py ask --collection sif --mode dry-run     # free: shows the requests and cost
python3 venus_researcher.py ask --collection sif --mode live        # real Claude (asks first, $0.50 cap)
```
- `fetch` asks [NASA ADS](https://ui.adsabs.harvard.edu) for up to 20 papers (`--rows`, max 25) and saves them in
  `collections/<name>/`, which git ignores. Use `--query` for your own ADS search, e.g.
  `--query 'abs:"Sif Mons" AND abs:(flow OR emissivity)'`.
- **Trust** comes from ADS's own refereed flag: peer-reviewed = high, preprint or conference abstract = medium,
  anything else = low (never cited). `world/venues.json` still wins for any venue it lists.
- Only plain code talks to ADS, at one fixed https address, with the token in a header. The Reader still sees the
  papers only through its two quarantined tools, and every quote is still checked word for word.
- Needs a free ADS token (`NASA_ADS_TOKEN`). Real *answers* also need Claude (`ANTHROPIC_API_KEY`), because the demo
  stand-ins can't read real papers.

## API keys (the spot)
Keys live **outside** this folder, in `~/.config/venus-researcher/keys.env`, which only you can read (mode 600).
It already exists with empty lines. Open it in a text editor and paste your key after `ANTHROPIC_API_KEY=`.
- The app refuses the file if other users can read it, never prints or logs a key, and a key set in your shell wins.
- `NASA_ADS_TOKEN=` is there for the future real paper search.
- `scan` checks that no key has slipped into this folder and that the key file is still private.
- API use is billed separately from a Claude subscription.

## Why no RAG
The research policy is 7 short paragraphs (~200 words), so the whole thing goes straight into the Writer's instructions
with its paragraph tags. That means one less tool and one less model call per question, and no "wrong paragraph found".
The policy is still **pinned**: edit it and `write_cited_report` is quarantined until you review it and run `repin`.
The citation rule now checks that a cited `[research_policy.md para N]` really exists. RAG is worth bringing back if you
add a big library, such as your own Venus notes or downloaded PDFs.

## What's new compared with research_guard
- **Weighing:** the Writer records how it judged every card (`P18=disputes`, `P07=set_aside`). You can see why each
  answer came out the way it did, and self-improvement now works with real Claude too, not only the scripted demo.
- `ask` takes your own question (dry-run or live).
- The policy goes in the Writer's instructions; there's no `search_policy` tool.

## Known limits (same as before)
- A planted sentence written like a finding (P18) passes the Checks and reaches the Writer; only trust weighting and more
  independent sources stop it.
- The citation rule checks that each sentence has a valid tag, not that the paper says what the sentence claims.
- The exam (8 questions) and training days are toys written by the same person. A real exam must be bigger and independent.
- The built-in questions use the pretend collection (18 made-up papers). Real papers come from `fetch`.
- The live path hasn't been run yet (no key). The first live run is the real test.
