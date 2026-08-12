# bioconductor_bridge

Bioconductor package discovery and workflow recommendation: given a task description (or file-format hint), scores candidate Bioconductor packages, detects the matching analysis domain, and suggests a fixed container-first workflow template. Port of ClawBio 1.x [`bioconductor-bridge`](https://github.com/ClawBio/ClawBio/tree/main/skills/bioconductor-bridge).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
run_demo_recommendation
```

One step. `scripts/bioconductor_bridge.py` is a single coherent CLI
entrypoint — it internally branches between `--demo`, live `--search`/
`--recommend`/`--docs-search`/`--package-details`/`--package-docs`, fixed
`--workflow`, local `--setup` inspection, `--list-domains`, and opt-in
`--install` modes based on which flags are passed, but that branching is
Python `argparse` logic inside the script, not YAML conditionals.
`pipeline.yaml` fixes the DAG's one step to the `--demo` invocation — see
"Scope of this port" below for why.

## Inputs

None. The `--demo` invocation is fully self-contained: it recommends
packages for a hardcoded task ("bulk RNA-seq differential expression from a
count matrix") against a bundled fixture catalog and needs no `--input`
from `clawbio start`.

## Outputs (emits)

| Emit | Path under `{out}` | Description |
|---|---|---|
| `report_md` | `report.md` | Markdown report: query, detected domain, recommended packages, suggested workflow, setup status |
| `result_json` | `result.json` | Machine-readable envelope: recommendations, workflow, setup status, official links |
| `recommended_packages_csv` | `tables/recommended_packages.csv` | Scored package table (name, domains, workflow role, score, containers, input formats) |

The script also writes its own `reproducibility/` subdirectory
(`commands.sh`, `environment.yml`, `install_packages.R`,
`starter_workflow.R`, `sessionInfo.txt`, `checksums.sha256`) inside `{out}`
— this is 1.x behavior kept as-is; it's redundant with (not a replacement
for) `clawbio bundle`'s run-level bundle, and is not declared as a pipeline
`emits` (same convention as `skills/bigquery_public` and
`skills/ukb_navigator`).

## Scope of this port: demo mode only in the DAG

The 1.x skill's real value is *live* package discovery: `--search`,
`--recommend`, and `--docs-search` fetch current Bioconductor `VIEWS`
metadata via `Rscript`/`BiocManager::repositories()` and rerank top
candidates against live package-page HTML (`fetch_package_documentation()`
does an HTTP `GET` per candidate). `--package-details`/`--package-docs`
fetch a single package's live documentation. `--setup` inspects the local R
/ BiocManager installation and, if BiocManager is already installed,
live-validates it with `BiocManager::valid()`. `--install` runs a real
`BiocManager::install(...)` — a genuine environment mutation. None of these
belong in a `pipeline.yaml` step: which mode to run is exactly the kind of
runtime branching `pipeline.yaml` cannot express (no `if:`/`when:`, no
fan-out beyond declared steps — see `CLAUDE.md`), live network calls aren't
reproducible run-to-run, and this sandbox has neither `Rscript` nor
internet access to Bioconductor guaranteed.

**Even `--demo` is not offline out of the box in 1.x.** Two live
dependencies hide inside it:

1. `load_catalog()` normally shells out to `Rscript` to fetch the current
   Bioconductor `VIEWS` index over the network. 1.x already ships an escape
   hatch for this — a `CLAWBIO_BIOC_FIXTURE_JSON` environment variable that,
   when set, returns a bundled JSON catalog instead (1.x's own test suite
   uses this). This port keeps that logic unchanged and points it at
   [`data/demo_catalog.json`](data/demo_catalog.json) (5 packages —
   `SummarizedExperiment`, `DESeq2`, `VariantAnnotation`, `AnnotationHub`,
   `GenomicRanges` — copied from 1.x's own test fixture
   `tests/test_bioconductor_bridge.py::SAMPLE_CATALOG`).
2. Regardless of mode, `recommend_packages_with_docs()` reranks the top
   candidates against **live** package-page HTML via
   `fetch_package_documentation()` — an `urllib` HTTP `GET` per candidate,
   with no offline mode in 1.x. This port adds a `CLAWBIO_BIOC_OFFLINE`
   environment-variable guard in
   [`scripts/bioc_recommender.py`](scripts/bioc_recommender.py)
   (`fetch_package_documentation()`) that short-circuits to `None` — no
   request attempted — when set, so the doc-reranking step falls back to
   the (already deterministic) catalog-only score.

`pipeline.yaml`'s one step sets both `CLAWBIO_BIOC_FIXTURE_JSON` and
`CLAWBIO_BIOC_OFFLINE` on the `--demo` invocation, so the whole run is
offline, deterministic, and always available: no `Rscript`, no network, no
environment mutation.

Full CLI surface is still in `scripts/bioconductor_bridge.py` and can be
run directly, outside the `clawbio` DAG, once `Rscript` + Bioconductor are
available:

```bash
# Live package search (needs Rscript + internet, or set
# CLAWBIO_BIOC_FIXTURE_JSON to skip the live catalog fetch)
python3 skills/bioconductor_bridge/scripts/bioconductor_bridge.py \
  --search "single-cell QC packages" --output /tmp/bioc_search

# Recommend packages for a task, with a file-format hint
python3 skills/bioconductor_bridge/scripts/bioconductor_bridge.py \
  --recommend "annotate variants from a VCF" --format .vcf --output /tmp/bioc_recommend

# Fixed workflow template for a domain
python3 skills/bioconductor_bridge/scripts/bioconductor_bridge.py \
  --workflow "single-cell RNA-seq" --output /tmp/bioc_workflow

# Local R/BiocManager setup inspection (no mutation)
python3 skills/bioconductor_bridge/scripts/bioconductor_bridge.py \
  --setup --output /tmp/bioc_setup

# Explicit install (mutates the local R environment — never run by
# pipeline.yaml)
python3 skills/bioconductor_bridge/scripts/bioconductor_bridge.py \
  --install DESeq2,ComplexHeatmap --output /tmp/bioc_install
```

## Dependencies

- Python >= 3.10, stdlib only, for the `--demo` path this pipeline runs
  (with `CLAWBIO_BIOC_FIXTURE_JSON` + `CLAWBIO_BIOC_OFFLINE` set as above).
- `Rscript` plus a Bioconductor R installation (`BiocManager`) — see
  [environment.yml](environment.yml) — required only for live
  `--search`/`--recommend`/`--workflow`/`--docs-search`/
  `--package-details`/`--package-docs`/`--setup`/`--install` run directly
  via `scripts/bioconductor_bridge.py`, not for `clawbio start`/`next`/
  `open`/`done`/`bundle` against this `pipeline.yaml`. `--workflow`,
  `--setup`, and `--list-domains` also call `load_catalog()` internally, so
  they too need either `Rscript`+network or `CLAWBIO_BIOC_FIXTURE_JSON` set.

## Demo fixture

[`data/demo_catalog.json`](data/demo_catalog.json) — a 5-package
Bioconductor metadata catalog (`SummarizedExperiment`, `DESeq2`,
`VariantAnnotation`, `AnnotationHub`, `GenomicRanges`) in the same shape
`load_catalog()` builds from a live `VIEWS` fetch, copied from 1.x's own
`tests/test_bioconductor_bridge.py::SAMPLE_CATALOG` test fixture. Under
1 KB.

## Run

```bash
clawbio start skills/bioconductor_bridge
clawbio next                        # -> run_demo_recommendation
clawbio open run_demo_recommendation
# (run the printed command)
clawbio done run_demo_recommendation \
  --output report_md=.clawbio-run/out/report.md \
  --output result_json=.clawbio-run/out/result.json \
  --output recommended_packages_csv=.clawbio-run/out/tables/recommended_packages.csv

clawbio bundle
```
