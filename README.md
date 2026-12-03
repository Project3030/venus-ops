# Venus Ops

A safety-first Venus paper researcher, and a read-only window onto how it reaches its answers.

| Folder | What it is |
|---|---|
| [`research_app/`](research_app/) | **Venus Researcher**: a quarantined Reader, plain-code Checks and a Writer that never sees a paper. It has 8 gates, tool pinning, a model router and fenced self-improvement. See its [README](research_app/README.md). |
| [`venus_ops/`](venus_ops/) | **Venus Ops**: exports a researcher run as a snapshot for a page with a Magellan map, a pipeline replay and evidence scales. Phases 1–2 (exporter, page with pipeline replay) are built. See the [plan](docs/PLAN_venus_ops.md). |

Needs Python 3.10 or newer and no extra packages. It runs offline for free in demo mode.

## Quick start
```bash
python3 research_app/venus_researcher.py run      # first run pins the tools (trust on first use)
python3 research_app/venus_researcher.py scan     # 17 safety checks
python3 research_app/venus_researcher.py fetch "Is Sif Mons active?" --name sif   # real papers (needs an ADS token)
python3 venus_ops/export_run.py                   # save a demo run to venus_ops/runs/
python3 venus_ops/build_page.py                   # build venus_ops/runs/venus_ops.html, then open it
python3 venus_ops/check_ops.py                    # Venus Ops safety checks
```

## API keys
Never in this repository. The researcher reads them from `~/.config/venus-researcher/keys.env`, a private file
outside the folder. Live runs happen only in `research_app`, after you type "yes". Venus Ops never runs live.

## Data and credits
- **The built-in paper collection is fictional.** All 18 abstracts and their authors are invented for testing the
  defences. Real journal names are used only so the trust rules have something to work with. None of these papers
  exist, so please don't cite them. Real papers come only from the `fetch` command (NASA ADS).
- Map: *Venus Magellan Global C3-MDIR Mosaic*, USGS Astrogeology Science Center / NASA (public domain),
  [astrogeology.usgs.gov](https://astrogeology.usgs.gov/search/map/venus_magellan_global_c3_mdir_mosaic_2025m).
  The repository uses the 1024×512 preview image.
