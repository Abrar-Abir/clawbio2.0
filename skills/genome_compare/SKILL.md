# genome_compare

Pairwise genome comparison: computes Identity By State (IBS) between a user's 23andMe genotype file and George Church's public PGP-1 reference genome, then estimates continental ancestry composition via an EM admixture algorithm over ancestry-informative markers (AIMs). Port of ClawBio 1.x [`genome-compare`](https://github.com/ClawBio/ClawBio/tree/main/skills/genome-compare).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
compare_genomes
```

One step. The 1.x script (`genome_compare.py`'s `run_comparison`) is a
single coherent invocation — parse input + reference → compute IBS →
estimate ancestry (EM admixture) → render 4 figures → write report + result.json
— with no internal stage boundary worth splitting into a DAG. Same
"multiple emits, one step" pattern as `claw_ancestry_pca` (see
`pipeline-schema.md`).

## Inputs

| Name | Required | Description |
|---|---|---|
| `input` | yes | Path to the user's 23andMe raw-data file (`.txt` or `.txt.gz`: `rsid\tchromosome\tposition\tgenotype`). For the demo, use the bundled `data/manuel_corpas_23andme.txt.gz`. |

The reference genome (George Church, PGP-1) and the AIMs panel are bundled
skill assets, not pipeline inputs — `command_template` points at them via
`{skill_dir}` directly, matching how `--reference`/`--aims-panel` default in
the 1.x CLI.

## Outputs (all from `compare_genomes`)

| Emit | Path (under `{out}`) | Description |
|---|---|---|
| `report_md` | `report.md` | Summary, IBS analysis + population context, chromosome breakdown, ancestry composition, methods, reproducibility |
| `result_json` | `result.json` | Machine-readable IBS score, per-chromosome breakdown, ancestry composition |
| `chromosome_ibs_png` | `figures/chromosome_ibs.png` | Per-chromosome IBS bar chart + overlap-count overlay |
| `ancestry_pie_png` | `figures/ancestry_pie.png` | Pie chart of estimated continental ancestry |
| `ibs_context_png` | `figures/ibs_context.png` | IBS score on a relationship-spectrum gauge |
| `ancestry_comparison_png` | `figures/ancestry_comparison.png` | Stacked-bar ancestry comparison: you vs. a reference individual |

## What this skill actually computes (read before relying on it)

Unlike `claw_ancestry_pca` (whose upstream SGDP-panel claim turned out to be
entirely aspirational — no such file exists anywhere in the 1.x repo), this
skill's core claims **do hold up**:

- **George Church's PGP-1 genome is real and bundled.** The 1.x
  `data/george_church_23andme.txt.gz` is genuine 23andMe-format data
  (569,226 SNPs across chr1–22, X, Y, MT, build 36) — verified by reading it
  directly, not just trusting the docs.
- **The AIMs panel is real.** `data/aims_panel.json` has 65 ancestry-informative
  markers with real per-population (AFR/EUR/EAS/SAS/AMR) alt-allele
  frequencies sourced from 1000 Genomes Phase 3 + published AIM panels (Kidd
  2014, Kosoy 2009), used directly by the EM admixture step.
- **Manuel Corpas's known 23andMe ancestry composition is real**
  (`data/manuel_ancestry.json`) — used only as a ground-truth comparison
  row in the report when the input is his demo file, not fed into the
  estimation itself.

**A real pre-existing accuracy issue, not a porting artifact**: running this
port's unchanged `estimate_ancestry()` on Manuel Corpas's genotypes prints
`WARNING: EM admixture did not converge in 200 iterations` and estimates
EUR≈54.9%/AFR≈28.8%/EAS≈14.4% — nowhere near his verified 97.7% European
(`data/manuel_ancestry.json`). This is **not** an artifact of this port's
~6,000-SNP subsample: re-running the identical `estimate_ancestry()` against
the full, unmodified 1.x `manuel_corpas_23andme.txt.gz` (575,539 SNPs,
straight from the upstream repo) reproduces the exact same
non-convergence warning and the exact same 47/65-AIMs, EUR≈54.9% result.
The EM admixture implementation itself does not reliably recover known
ancestry on this AIMs panel — flagging this as a real limitation of the
ported (and upstream) algorithm, separate from the demo-fixture size
tradeoff below.

**One adaptation made for this port**: the full 1.x `george_church_23andme.txt.gz`
and `manuel_corpas_23andme.txt.gz` are ~4.8 MB each (569K–576K SNPs) —
too large to bundle per this repo's data-size convention (see
`skill-architecture-assessment.md`'s "genuinely small" bar for demo
fixtures). This port ships a **stratified ~6,000-SNP subsample** of each
(deterministic seed, proportional per-chromosome sampling from the ~547K
SNPs shared between the two files, with all 65 AIMs-panel rsids forced in
when present in the source file) — real genotype calls, not fabricated
data, just fewer of them. Consequences:

- IBS scores and per-chromosome breakdowns will differ numerically from the
  1.x docs' quoted "~0.74" (computed on the full ~547K-SNP overlap); they
  are still computed the same way, over real overlapping genotypes.
- Ancestry estimation uses 45–49 of the 65 AIMs (vs. up to 65 on the full
  files) — fewer markers than the full file would offer, but a real,
  non-trivial EM fit, not a degenerate uniform fallback.
- If exact 1.x-reported numbers are needed, re-run with the full files from
  the upstream repo (`/skills/genome-compare/data/*.txt.gz`) via
  `--reference`/`--input` pointing outside this skill's `data/` dir.

**Also changed**: 1.x's `--demo` CLI flag both selected the input file *and*
toggled the "known ground truth" report section. `pipeline.yaml` has no
conditional/boolean-flag mechanism (`{var}` substitution only — see
CLAUDE.md), so `command_template` can't conditionally add `--demo`. Per
CLAUDE.md's guidance to put branching logic inside the script, not the YAML,
`scripts/genome_compare.py::_is_demo_input()` content-hashes the input
against the bundled Manuel Corpas fixture and shows the ground-truth section
only when they match — no flag needed, and a real user's own file never
gets a spuriously-labeled "ground truth" section.

## Dependencies

- Python ≥ 3.10
- `numpy` >= 1.24
- `matplotlib` >= 3.7 (figures are skipped, not fatal, if unavailable —
  matches 1.x behavior)
- No `clawbio.common.*` shared library (1.x-only): `scripts/genome_compare.py`
  inlines a dependency-free 23andMe parser, sha256 helper, and
  `result.json` envelope writer. Same pattern as `skills/rnaseq_de` and
  `skills/claw_ancestry_pca`. The 1.x `stage_from_icloud` macOS-specific
  file-locking workaround was dropped (irrelevant to CLI-driven runs with
  ordinary local paths) — same precedent as `claw_ancestry_pca`.

## Run

```bash
clawbio start skills/genome_compare \
  --input input=skills/genome_compare/data/manuel_corpas_23andme.txt.gz
clawbio next                     # -> compare_genomes
clawbio open compare_genomes     # prints the rendered command; run it yourself
clawbio done compare_genomes \
  --output report_md=.clawbio-run/out/report.md \
  --output result_json=.clawbio-run/out/result.json \
  --output chromosome_ibs_png=.clawbio-run/out/figures/chromosome_ibs.png \
  --output ancestry_pie_png=.clawbio-run/out/figures/ancestry_pie.png \
  --output ibs_context_png=.clawbio-run/out/figures/ibs_context.png \
  --output ancestry_comparison_png=.clawbio-run/out/figures/ancestry_comparison.png
clawbio bundle
```

## Demo fixture

`data/manuel_corpas_23andme.txt.gz` vs. `data/george_church_23andme.txt.gz`
(~60 KB each, ~6,000 SNPs, stratified subsample — see discrepancy note
above) + `data/aims_panel.json` (65 AIMs, unmodified from 1.x) +
`data/manuel_ancestry.json` (Manuel Corpas's verified 23andMe ancestry
report, unmodified from 1.x, used for the ground-truth report section).
Runs the full pipeline with no external downloads.
