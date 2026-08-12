# clinpgx

Query the ClinPGx REST API (https://api.clinpgx.org/) for pharmacogenomic gene-drug data: gene info, clinical annotations, CPIC/DPWG guidelines, and FDA drug labels, rendered into a markdown report with CSV tables. Port of ClawBio 1.x [`clinpgx`](https://github.com/ClawBio/ClawBio/tree/main/skills/clinpgx).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
query
```

Single step, two emits. `query_gene()`/`query_drug()` in the source script each run their own sequential chain of API calls (gene or chemical lookup, then annotations, then guidelines/labels) inside one function call — there is no separable "resolve" stage to fan out from, unlike `gwas_lookup`'s `resolve_variant -> 8 parallel fetches -> merge`. One script invocation does gene lookup, drug lookup, annotation/guideline/label retrieval, and report rendering in a single pass.

## Inputs

| Name | Required | Description |
|---|---|---|
| `genes` | yes | Comma-separated HGNC gene symbols, e.g. `CYP2D6,CYP2C19`. May be an empty string if querying drugs only. |
| `drugs` | yes | Comma-separated drug names, e.g. `warfarin,codeine`. May be an empty string if querying genes only. |

Both inputs are declared `required: true` even though either may be empty — `pipeline.yaml` v1 has no conditional-placeholder mechanism, so an *omitted* optional input would leave its `{var}` unresolved at `open` time (see `claw_ancestry_pca/pipeline.yaml` for the same reasoning applied to `pop_map`). Pass an empty string (`--input drugs=`) to skip one side of the query; the script's own "at least one of genes/drugs" check still applies — passing both empty exits non-zero.

## Outputs

| Emit | Path (under `{out}`) | Description |
|---|---|---|
| `report_md` | `report.md` | Full markdown report: per-gene/per-drug tables, CPIC/DPWG guidelines, FDA labels, methods, attribution, disclaimer |
| `result_json` | `result.json` | Machine-readable envelope: summary counts + full `gene_results`/`drug_results` data |

The script also writes `tables/clinical_annotations.csv`, `tables/guidelines.csv`, and `tables/drug_labels.csv` under `{out}` whenever the corresponding data is non-empty — mirroring the upstream 1.x output structure. These are not declared as pipeline `emits` because they're conditional on query results (e.g. a gene with no guidelines writes no `guidelines.csv`); a declared emit that isn't guaranteed to exist would break `clawbio done` (see `USAGE.md`'s `not a file` refusal).

## Dependencies

- Python >= 3.10
- `requests` >= 2.28.0 (HTTP client for the live API)

**Live API by default.** Each gene/drug query hits `https://api.clinpgx.org/v1` (rate-limited to ~2 req/sec, with a 24-hour local response cache at `~/.clawbio/clinpgx_cache/` by default). No credentials required.

**Offline demo mode.** Before making any network call for a given gene or drug, the script checks `{skill_dir}/data/demo_gene_<symbol>.json` / `demo_drug_<name>.json` (cache-first, same pattern as `gwas_lookup/scripts/fetch_api.py`). This repo bundles `data/demo_gene_cyp2d6.json` and `data/demo_drug_codeine.json` — querying `genes=CYP2D6` and/or `drugs=codeine` runs entirely offline. Fixtures hold raw ClinPGx-API-shaped payloads, so they flow through the same `extract_*` functions a live response would; only the network fetch is skipped. Any other gene/drug symbol falls through to the live API.

## Run

```bash
# Offline (bundled CYP2D6 + codeine fixtures)
clawbio start skills/clinpgx --input genes=CYP2D6 --input drugs=codeine
clawbio next                        # -> query
clawbio open query
# (run the printed command)
clawbio done query \
  --output report_md=.clawbio-run/out/report.md \
  --output result_json=.clawbio-run/out/result.json
clawbio bundle
```

```bash
# Live API (any other gene/drug)
clawbio start skills/clinpgx --input genes=CYP2C19 --input drugs=
clawbio next / open / done   # loop until bundle
clawbio bundle
```

## Gotchas (carried over from 1.x)

- Only the first matching gene/chemical record is used per query (`genes[0]`, `chemicals[0]`) — ambiguous symbols silently resolve to the API's first hit.
- A gene or drug not found in ClinPGx does not fail the step; it emits a `found: false` stub in `result.json` and a "(not found)" section in the report, so the run still completes.
- Evidence levels, CPIC/DPWG guideline text, and FDA label content are third-party ClinPGx/PharmGKB/CPIC data, licensed CC BY-SA 4.0 — attribution is included in every report.
- *ClawBio is a research and educational tool. It is not a medical device and does not provide clinical diagnoses. Consult a healthcare professional before making any medical decisions.*
