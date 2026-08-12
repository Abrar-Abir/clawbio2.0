# galaxy_bridge

Galaxy tool discovery, recommendation, and execution — search, browse, and run 8,000+ bioinformatics tools from usegalaxy.org, with multi-signal tool recommendation and workflow-template suggestions. Port of ClawBio 1.x [`galaxy-bridge`](https://github.com/ClawBio/ClawBio/tree/main/skills/galaxy-bridge).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
demo
```

One step. `galaxy_bridge.py` has five other modes (`--search`, `--list-categories`,
`--tool-details`, `--recommend`, `--workflow`) that only touch the bundled local
catalog and need no credentials, plus `--run`, which submits a real job to a
remote Galaxy server. None of those are wired into `pipeline.yaml`:

- `--search` / `--list-categories` / `--tool-details` / `--recommend` / `--workflow`
  are deterministic and offline, but they're query tools with open-ended
  arguments (a search string, a task description) — not a fixed pipeline step.
  Run them directly (see Run section below).
- `--run` submits a job to a live Galaxy server (upload → execute → poll →
  download) and requires `GALAXY_URL`/`GALAXY_API_KEY`. Real side effects,
  requires credentials this sandbox doesn't have — excluded from the DAG per
  the same policy as `bigquery_public`/`ukb_navigator`'s live modes.

`--demo` is the one mode the upstream `SKILL.md` documents as "offline, no API
key" — a simulated FastQC run with pre-cached, seeded (deterministic) results.
That's the DAG's single step.

## Inputs

None. The `demo` step takes no `clawbio start --input` arguments.

## Outputs

| Emit | Producer | Description |
|---|---|---|
| `fastqc_html` | `demo` | Simulated FastQC HTML report (`fastqc_demo_output.html`) |
| `result_json` | `demo` | Machine-readable QC module results (`result.json`) |
| `report_md` | `demo` | Markdown summary report (`report.md`) |

The step also writes `demo_reads.fq` (seeded synthetic FASTQ) and
`reproducibility/commands.sh` into `{out}` as non-emit side files, mirroring
the 1.x skill's own bundle — the real reproducibility bundle for the run
still comes from `clawbio bundle`.

## Dependencies

**`--demo` (the DAG path) needs nothing beyond the Python 3.9+ stdlib.**
`bioblend` is imported lazily inside `get_galaxy_instance()` and is only
ever reached by `--run`; `tool_recommender.py` (used by `--recommend` /
`--workflow`) is stdlib-only (`json`, `math`, `re`, `sys`, `pathlib`).

**Live modes** (`--run`, and optionally `--search`/`--tool-details` against a
live server rather than the bundled catalog) need:
- `bioblend` (Galaxy Python SDK) — `pip install bioblend`
- `GALAXY_URL` env var (default `https://usegalaxy.org`)
- `GALAXY_API_KEY` env var (register at usegalaxy.org) — required for `--run`

See [environment.yml](environment.yml) for the full conda-style spec.

## What was omitted from the bundled catalog data

- **`data/galaxy_catalog.json` (3.0 MB) — bundled as-is.** This is the actual
  tool index `search_catalog`/`recommend_tool`/`list_categories` query
  against (8,182 entries across 86 ToolShed categories); without it those
  modes have no data to search.
- **`galaxy_skills/` (207 generated per-tool `.md` stubs, ~820 KB) — NOT
  bundled.** These are a derived convenience layer produced by
  `generate_curated_skills.py` from `galaxy_catalog.json` — one short profile
  per curated tool. Nothing in `galaxy_bridge.py` or `tool_recommender.py`
  reads them at runtime (`CURATED_DIR` in the 1.x script is defined but
  unused); they exist purely as human-browsable documentation. Regenerate
  them if ever needed: `python generate_curated_skills.py` against the
  bundled catalog (that generator script itself was not ported — trivial to
  re-fetch from the 1.x source if the stub layer is wanted).
- **`generate_galaxy_catalog.py` (the catalog builder, hits the live Galaxy
  API) — NOT ported.** It's a one-time data-refresh tool, not part of the
  search/recommend/demo logic this skill runs.
- **`tests/` (1.x pytest suite) — NOT ported**, per this repo's convention of
  centrally wiring skill tests rather than carrying per-skill test dirs.

## Run

```bash
clawbio start skills/galaxy_bridge
clawbio next                # -> demo
clawbio open demo
# (run the printed command)
clawbio done demo \
  --output fastqc_html=<path>/fastqc_demo_output.html \
  --output result_json=<path>/result.json \
  --output report_md=<path>/report.md
clawbio bundle
```

Outside the DAG, the other modes run standalone against the bundled catalog:

```bash
python3 scripts/galaxy_bridge.py --search "metagenomics profiling"
python3 scripts/galaxy_bridge.py --list-categories
python3 scripts/galaxy_bridge.py --tool-details toolshed.g2.bx.psu.edu/repos/devteam/fastqc/fastqc/0.74+galaxy1
python3 scripts/galaxy_bridge.py --recommend "quality control on my sequencing reads" --format .fastq
python3 scripts/galaxy_bridge.py --workflow "RNA-seq differential expression"

# Live — requires GALAXY_URL / GALAXY_API_KEY, not part of the DAG:
GALAXY_API_KEY=... python3 scripts/galaxy_bridge.py --run fastqc --input reads.fq.gz --output /tmp/qc_results
```
