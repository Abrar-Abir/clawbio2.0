# gwas_prs

Polygenic risk score (PRS) calculation from DTC (23andMe/AncestryDNA) genetic data against PGS Catalog scoring files, with population-percentile risk categorisation. Port of ClawBio 1.x [`gwas-prs`](https://github.com/ClawBio/ClawBio/tree/main/skills/gwas-prs).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
resolve_scores  ─┐
                  ├─> calculate_prs -> report
parse_genotype  ─┘
```

4 steps. `resolve_scores` and `parse_genotype` are independent siblings —
neither depends on the other's output — and can run in either order.
`calculate_prs` fans in on both (`prereqs: [resolve_scores, parse_genotype]`,
gated on `scoring_manifest_json` + `genotype_json`). `report` fans in on
`parse_genotype` (for input-file metadata/checksum) and `calculate_prs`.

This split exists because the 1.x script (`gwas_prs.py`) genuinely mixes two
independent concerns behind one CLI invocation: deciding *which* PGS Catalog
scoring file(s) to score against (bundled curated data, or a live PGS
Catalog fetch as fallback), and parsing the patient's genotype file. Neither
reads the other's output. This mirrors `claw_metagenomics`'s
independent-stages-then-fan-in shape, scaled down from 3 parallel stages to
2 since `gwas_prs` doesn't have metagenomics' three-way split (taxonomy /
resistome / functional).

Not modelled as a per-score fan-out (a step per PGS ID, like `gwas_lookup`'s
8 parallel API fetches): the score list is a *runtime-supplied string*
(`--input pgs_ids=...`), not a fixed set of steps known at `pipeline.yaml`
authoring time, so it can't be expressed as explicit static steps without
either hardcoding all 6 curated IDs as separate steps (brittle — breaks the
moment a caller asks for a 7th score) or introducing dynamic fan-out (forbidden
by `CLAUDE.md`: "no fan-out beyond explicitly declared steps"). `resolve_scores`
instead resolves the whole requested list in one step and hands a manifest to
`calculate_prs`, which loops over it internally — the loop is inside the
Python script body, not in the YAML.

## Inputs

| Name | Required | Description |
|---|---|---|
| `genotype_file` | yes | Path to a 23andMe or AncestryDNA raw genotype export (`.txt`, optionally `.gz`) |
| `pgs_ids` | yes | Comma-separated PGS Catalog IDs (e.g. `PGS000013,PGS000011`), or the literal `all` for all 6 bundled curated scores |

## Outputs

| Emit | Step | Path (under `{out}`) | Description |
|---|---|---|---|
| `scoring_manifest_json` | `resolve_scores` | `scoring_manifest.json` | Resolved scoring file(s): path, trait, metadata, reference distribution, source (`bundled`/`fetched`/`error`) per requested PGS ID |
| `genotype_json` | `parse_genotype` | `genotype.json` | Detected format, total SNP count, `{rsid: genotype}` map |
| `results_json` | `calculate_prs` | `prs_results.json` | Per-score raw PRS, variant coverage, percentile, risk category, per-variant contributions |
| `variants_csv` | `calculate_prs` | `prs_variants.csv` | Flat per-variant table (pgs_id, rsid, genotype, dosage, weight, contribution, status) across all scores |
| `report_md` | `report` | `report.md` | Narrative Markdown report: summary table, per-score detail, methods, limitations, disclaimer |
| `result_json` | `report` | `result.json` | Machine-readable summary + data envelope (skill/version/checksum/summary/data) |

## Scoring model

Standard additive dosage model, unchanged from the 1.x source:

```
PRS = sum(dosage_i * effect_weight_i)
```

`dosage_i` is the effect-allele copy count (0, 1, or 2) at variant *i*;
`effect_weight_i` is the log-odds-ratio/beta from the PGS Catalog scoring
file. Missing genotypes are excluded from the sum; coverage (`variants_used
/ variants_total`) is reported per score, and scores below `--min-overlap`
(default 0.5, hardcoded in `scripts/calculate_prs.py`, not exposed as a
pipeline input — see "What changed" below) are skipped.

Percentile estimation is tiered: (1) curated EUR mean/SD reference
distribution (`data/curated_scores.json`) via `math.erf`-based normal CDF —
exact, not the "scipy or approximation" fallback the 1.x SKILL.md describes,
since `math.erf` is exact and unconditional in the shipped code; (2) if no
curated reference exists, an allele-frequency-derived Hardy-Weinberg
estimate when the scoring file carries `allelefrequency_effect` for ≥ 3
variants; (3) otherwise unavailable.

**Risk category thresholds — code vs. prose mismatch inherited from 1.x**:
the 1.x `SKILL.md` prose says Low `< 20th` / Average `20th–80th` / Elevated
`80th–95th` / High `> 95th` percentile, but the shipped `RISK_CATEGORIES`
constant in `gwas_prs.py` actually uses **25/75/95** as the cut points. This
port is faithful to the executed code (`scripts/calculate_prs.py`'s
`RISK_CATEGORIES`), not the prose, per the same "port the actual script, not
the marketing copy" precedent as `claw_ancestry_pca`.

## Curated scores (bundled, offline)

`data/curated_scores.json` + 6 harmonised scoring files, all copied
verbatim from the 1.x skill's `data/` (largest is 5.5 KB — the full-size PGS
Catalog scoring files these were derived from can run into the tens of MB
for genome-wide scores; these are the already-small curated subset 1.x
shipped, not further trimmed):

| PGS ID | Trait | Variants | Publication |
|---|---|---|---|
| PGS000013 | Type 2 diabetes | 8 | Vassy et al. (2014) |
| PGS000011 | Atrial fibrillation | 12 | Tada et al. (2014) |
| PGS000004 | Coronary artery disease | 46 | Abraham et al. (2016) |
| PGS000001 | Breast cancer | 77 | Mavaddat et al. (2015) |
| PGS000039 | Body mass index | 97 | Khera et al. (2019) |
| PGS000057 | Prostate cancer | 147 | Schumacher et al. (2018) |

Reference distributions (mean/SD, EUR population) come from the same file
and are only valid when the individual's genetic ancestry broadly matches
EUR — see Safety below.

## Dependencies

- Python ≥ 3.9, standard library only (`json`, `csv`, `gzip`, `math`,
  `urllib.request`) — see `environment.yml`.
- **No live PGS Catalog network dependency for the offline/demo path.**
  `--input pgs_ids=all` (or any subset of the 6 curated IDs above) resolves
  entirely from bundled `data/`, no network calls.
- **Live network dependency for any PGS ID not in the curated 6.**
  `resolve_scores` falls back to `GET https://www.pgscatalog.org/rest/score/{id}`
  + `GET https://ftp.ebi.ac.uk/.../ScoringFiles/Harmonized/{id}_hmPOS_GRCh37.txt.gz`
  via stdlib `urllib.request` (no `requests` dependency, unlike 1.x). On any
  fetch failure — no network, unknown ID, HTTP error — that ID is recorded as
  an `error` entry in the manifest and skipped by `calculate_prs` with a
  warning, rather than failing the run (same graceful-degradation pattern as
  `gwas_lookup`'s API fetches).
- **Genetic data never leaves the machine.** Only PGS *scoring metadata*
  (trait definitions, effect weights) is ever fetched over the network — the
  patient's genotype file and computed scores are not uploaded anywhere.

## What changed from the 1.x script

- `clawbio.common.parsers` / `clawbio.common.checksums` / `clawbio.common.report`
  (1.x shared library, does not exist in this repo) are inlined
  dependency-free in `scripts/parse_genotype.py` and `scripts/report.py`,
  same precedent as `claw_ancestry_pca` and `rnaseq_de`. Only the 23andMe
  and AncestryDNA parsers are ported (the two formats `gwas-prs`'s own
  `SKILL.md` documents) — VCF/MyHeritage parsing lived in the shared library
  for *other* 1.x skills, not `gwas-prs` itself, so it's out of scope here.
- 1.x's `requests`-based `PGSCatalogClient` (rate limiting, on-disk response
  cache, pagination) is replaced with a minimal stdlib `urllib.request` fetch
  in `resolve_scores.py`: no rate limiting/caching/pagination, since the
  demo/offline path never needs it and this port doesn't implement the
  1.x `--trait` search mode (see below).
- 1.x's `--trait "type 2 diabetes"` search mode (query PGS Catalog by trait
  name, auto-select the best-matching EFO term, download all associated
  scores) is **not ported**. It returns a runtime-variable number of scores
  discovered from a live API call — fundamentally incompatible with a
  static DAG of explicitly declared steps (`CLAUDE.md`: "no fan-out beyond
  explicitly declared steps"). Use `--input pgs_ids=<id1,id2,...>` with IDs
  looked up via `https://www.pgscatalog.org/rest/trait/search?term=...`
  yourself, or invoke `resolve_scores.py` directly outside the DAG.
- `--min-overlap` (default 0.5) and genome build (`GRCh37`, matching all
  bundled data) are hardcoded in the scripts rather than exposed as pipeline
  inputs, to avoid an input that's optional in the 1.x CLI but would need to
  always resolve as a `{placeholder}` in `command_template` (unconditionally
  required once declared — see `pipeline-schema.md`).
- `matplotlib` bell-curve figure generation (optional in 1.x) is dropped —
  no figure step exists in this port; the Markdown report's percentile/
  Z-score/risk-category table conveys the same information textually.

## Run

Fully offline, using the bundled demo patient and all 6 curated scores:

```bash
clawbio start skills/gwas_prs \
  --input genotype_file=skills/gwas_prs/data/demo_patient_prs.txt \
  --input pgs_ids=all

clawbio next                    # -> resolve_scores
clawbio open resolve_scores     # prints the rendered command; run it yourself
clawbio done resolve_scores --output scoring_manifest_json=.clawbio-run/out/scoring_manifest.json

clawbio next                    # -> parse_genotype
clawbio open parse_genotype
clawbio done parse_genotype --output genotype_json=.clawbio-run/out/genotype.json

clawbio next                    # -> calculate_prs
clawbio open calculate_prs
clawbio done calculate_prs \
  --output results_json=.clawbio-run/out/prs_results.json \
  --output variants_csv=.clawbio-run/out/prs_variants.csv

clawbio next                    # -> report
clawbio open report
clawbio done report \
  --output report_md=.clawbio-run/out/report.md \
  --output result_json=.clawbio-run/out/result.json

clawbio bundle
```

For a single trait: `--input pgs_ids=PGS000013` (Type 2 diabetes). For a
PGS ID not in the curated 6, `resolve_scores` attempts a live fetch — network
required, degrades to a skip-with-warning on failure.

## Safety

- Same disclaimer and caveats as 1.x: not a medical device, no clinical
  diagnoses, percentile estimates only valid when the individual's ancestry
  broadly matches the EUR reference population, coverage below 50% should be
  treated as unreliable. The disclaimer text is reproduced verbatim in every
  `report.md` (see `scripts/report.py::DISCLAIMER`).
