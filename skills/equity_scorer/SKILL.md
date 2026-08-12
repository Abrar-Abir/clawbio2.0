# equity_scorer

Population-diversity/equity scoring from VCF genotype data or an ancestry CSV: heterozygosity, pairwise FST, PCA (VCF only), and a composite HEIM Equity Score with a markdown report. Port of ClawBio 1.x [`equity-scorer`](https://github.com/ClawBio/ClawBio/tree/main/skills/equity-scorer).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
score_equity
```

Single step. `scripts/equity_scorer.py` is one coherent invocation — detect
VCF vs CSV by extension, compute the relevant metrics, score HEIM, save
tables, render figures, write report + result.json — with no internal stage
boundary worth splitting into a DAG. VCF-vs-CSV branching lives inside the
script, not in `pipeline.yaml` (see `CLAUDE.md`'s "no Turing-complete YAML"
constraint), the same pattern `claw_ancestry_pca` and `rnaseq_de` use for
their own single-invocation scripts.

## Inputs

| Name | Required | Description |
|---|---|---|
| `input` | yes | Path to a multi-sample VCF (`.vcf`) or an ancestry CSV/TSV (`.csv`/`.tsv`) |
| `pop_map` | yes | Population map CSV (`sample_id`, `population`; flexible column names — see below) |
| `weights` | yes | HEIM component weights `RI,HB,FC,GS`, e.g. `0.35,0.25,0.20,0.20` |

`pop_map` and `weights` are required here even though the 1.x script treats
both as optional (`--pop-map` falls back to inferring population from the
sample-ID prefix, e.g. `AFR_001` → `AFR`; `--weights` defaults to
`0.35,0.25,0.20,0.20`). `pipeline.yaml` has no default-value or
conditional-input mechanism, so a `{pop_map}`/`{weights}` placeholder that
might not resolve would break `open` at runtime (see `pipeline-schema.md`).
Made required at the CLI-surface level, same precedent as `claw_ancestry_pca`;
the underlying fallback/default logic is still in
`scripts/equity_scorer.py::load_population_map` and `main()` if a future
multi-step port wants to expose it.

`pop_map` is only consumed when `input` is a VCF — the script ignores
`--pop-map` entirely for CSV input (CSV rows already carry a `population`
column). Pass any valid CSV path (e.g. reuse `data/demo_population_map.csv`)
when scoring a CSV input; it is a no-op in that mode.

## Outputs (emits)

| Emit | Path under `{out}` | Description |
|---|---|---|
| `report_md` | `report.md` | HEIM score breakdown, population table, methods, references |
| `result_json` | `result.json` | Machine-readable summary + full HEIM result envelope |
| `population_summary_csv` | `tables/population_summary.csv` | Per-population count/proportion (+ het, VCF mode only) |
| `heim_score_json` | `tables/heim_score.json` | Full HEIM result dict (same content as `result.json`'s `data` key) |
| `figure_gauge_png` | `figures/heim_gauge.png` | HEIM score gauge (0-100, rated Critical→Excellent) |
| `figure_ancestry_png` | `figures/ancestry_bar.png` | Population proportions vs global reference |

These six are the **intersection** of what both input modes produce — the
declared `emits` set for a `pipeline.yaml` step is fixed and must match
`done --output` exactly every run, so it can't include outputs one mode
skips. Running with a **VCF** input additionally writes (not declared as
`emits`, but present on disk under `{out}` after `done`):
`tables/fst_matrix.csv`, `tables/heterozygosity.csv`,
`figures/heterozygosity.png`, `figures/fst_heatmap.png`,
`figures/pca_plot.png`. CSV-mode runs never produce these — no genotype data
means no heterozygosity/FST/PCA to compute (see next section).

## Important: what this skill actually computes (read before relying on it)

Cross-checked the upstream 1.x `SKILL.md` against the shipped
`equity_scorer.py`, the same due-diligence pass done for `claw_ancestry_pca`.

**Dependency mismatch found.** The upstream `SKILL.md` lists `biopython`
(`>= 1.82`) as a required dependency, described as used "for VCF parsing via
`Bio.SeqIO`". **`equity_scorer.py` never imports `Bio` or `Bio.SeqIO`
anywhere.** VCF parsing (`parse_vcf`, ported here unchanged, just inlined
from the 1.x `clawbio.common.parsers.parse_vcf_matrix` shared helper — see
below) is a hand-rolled `GT`-field text parser: split on tabs, read the
`FORMAT` column to find the `GT` index, parse `0/1`/`1|0`/etc. into a
0/1/2/-1 genotype matrix. No Biopython call is involved at any point in the
VCF or CSV path. `biopython` is dropped from this port's `environment.yml`
as a result — see Dependencies below. The other "optional" deps the upstream
doc lists (`cyvcf2`, `seaborn`, `pysam`) are also never imported; not carried
over either.

**Everything else in the upstream doc checks out** against the actual
script:

- **FST** is genuinely computed as Nei's GST — `(HT - HS) / HT` per site,
  ratio of averages across polymorphic sites, floored at 0 — matching the
  upstream doc's "pairwise fixation index" description (the doc doesn't name
  the estimator; the code's docstring and the shipped test suite
  (`test_fst_report_label_matches_formula`) both explicitly guard against
  mislabeling this as "Hudson FST").
- **Heterozygosity** is genuinely computed from the VCF genotype matrix
  (observed = per-site het fraction; expected = 2pq from population allele
  frequencies) when the input is a VCF — **but not when the input is a
  CSV**: `run_csv_pipeline` uses a fixed table of published literature
  heterozygosity estimates per superpopulation (`AFR: 0.35, EUR: 0.27, …`),
  not anything derived from the input file. The report correctly flags this
  with an inline `> **Note**: Heterozygosity values are literature estimates
  (not computed from data)` when it happens — this port keeps that note
  verbatim (`het_source_note` in `generate_report`).
- **PCA** genuinely runs scikit-learn `PCA` on the VCF's own genotype
  matrix (mean-imputed missing calls, 0/1/2 encoding) — VCF mode only; CSV
  mode has no genotype data so no PCA is attempted or claimed.
- **No external reference panel** is merged in either mode (unlike the SGDP
  claim found to be false in `claw_ancestry_pca`'s 1.x source, this skill's
  1.x doc never claims one — "Global reference" in the report refers only to
  the hard-coded approximate 1000 Genomes superpopulation proportions
  (`GLOBAL_PROPORTIONS` dict) used for the Representation Index component,
  not a merged genotype panel).
- **HEIM Equity Score formula** (`w1*RI + w2*HB + w3*FC + w4*GS`, default
  weights `0.35/0.25/0.20/0.20`, weights normalized to sum to 1 before
  scoring) matches the upstream doc's methodology section exactly.

This port is faithful to the **actual script's** logic and honest about the
one place upstream's doc overstates a dependency (biopython), same posture
as `claw_ancestry_pca`'s SGDP note: flagging it rather than silently
dropping or silently keeping a dead dependency.

## Dependencies

- Python >= 3.9
- `numpy`, `pandas`, `scikit-learn`, `matplotlib` (see `environment.yml`) —
  all four are genuinely imported (numpy/pandas throughout; scikit-learn for
  `compute_pca`; matplotlib, `Agg` backend, for all five plot functions)
- `biopython` **omitted** — listed in 1.x's frontmatter but never imported;
  see the discrepancy note above
- `cyvcf2`, `seaborn`, `pysam` **omitted** — listed as "optional" in 1.x's
  frontmatter but never imported anywhere in the script

## Demo fixtures

Copied verbatim from the 1.x repo's `examples/` directory (the same fixtures
`claw_ancestry_pca`'s port bundles, since both skills' test suites load them
from the same shared `examples/` path in 1.x):

- `data/demo_populations.vcf` (126 KB, chr22, 500 biallelic SNPs, 50 samples
  across AFR/AMR/EAS/EUR/SAS)
- `data/demo_population_map.csv` (50 rows: `sample_id,population,superpopulation,country`)
- `data/sample_ancestry.csv` (20 rows: `sample_id,population,country` — no
  genotype data, exercises the CSV/literature-estimate code path)

## Run

VCF mode (computed heterozygosity/FST/PCA):

```bash
clawbio start skills/equity_scorer \
  --input input=skills/equity_scorer/data/demo_populations.vcf \
  --input pop_map=skills/equity_scorer/data/demo_population_map.csv \
  --input weights=0.35,0.25,0.20,0.20

clawbio next                  # -> score_equity
clawbio open score_equity     # prints the rendered command; run it yourself
clawbio done score_equity \
  --output report_md=.clawbio-run/out/report.md \
  --output result_json=.clawbio-run/out/result.json \
  --output population_summary_csv=.clawbio-run/out/tables/population_summary.csv \
  --output heim_score_json=.clawbio-run/out/tables/heim_score.json \
  --output figure_gauge_png=.clawbio-run/out/figures/heim_gauge.png \
  --output figure_ancestry_png=.clawbio-run/out/figures/ancestry_bar.png

clawbio bundle
```

CSV mode (literature-estimate heterozygosity, no FST/PCA) — pass any valid
`pop_map` path, it's a no-op for this mode:

```bash
clawbio start skills/equity_scorer \
  --input input=skills/equity_scorer/data/sample_ancestry.csv \
  --input pop_map=skills/equity_scorer/data/demo_population_map.csv \
  --input weights=0.35,0.25,0.20,0.20
# same next/open/done/bundle loop as above
```
