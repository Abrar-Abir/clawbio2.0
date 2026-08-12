# claw_ancestry_pca

Population-structure PCA on VCF genotype data: parses a cohort VCF into a genotype matrix, runs PCA (scikit-learn, mean-imputed missing calls), and renders a 4-panel figure plus a markdown report coloured by population label. Port of ClawBio 1.x [`claw-ancestry-pca`](https://github.com/ClawBio/ClawBio/tree/main/skills/claw-ancestry-pca).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
compute_pca
```

One step. The 1.x script (`ancestry_pca.py`) is a single coherent invocation —
parse VCF → assign populations → PCA → save tables → render figure → write
report + result.json — with no internal stage boundary worth splitting into
a DAG. It has one `emits` set with five outputs from one script call, the
same "multiple emits, one step" pattern used by any single-invocation
skill (see `pipeline-schema.md`).

## Inputs

| Name | Required | Description |
|---|---|---|
| `vcf` | yes | Path to the input VCF (`.vcf` or `.vcf.gz`), multi-sample, biallelic SNPs |
| `pop_map` | yes | CSV/TSV mapping `sample_id` to `population` (flexible column names: `sample_id`/`sample`/`id`/`iid`, `population`/`ancestry`/`pop`/`superpopulation`) |

`pop_map` is required here even though the 1.x script accepts an optional
`--pop-map` with fallback to inferring population from the sample-ID prefix
(e.g. `AFR_001` → `AFR`). `pipeline.yaml` has no conditional/optional-input
mechanism (see `CLAUDE.md`'s "no Turing-complete YAML" constraint), so a
`{pop_map}` placeholder that might not resolve would break `open` at
runtime. Made required at the CLI-surface level; the prefix-inference logic
itself is still in `scripts/ancestry_pca.py::load_population_map` if a
future multi-step port wants to expose it as a fallback path.

## Outputs (all from `compute_pca`)

| Emit | Path (under `{out}`) | Description |
|---|---|---|
| `report_md` | `report.md` | Variance table, population composition table, methods, references |
| `result_json` | `result.json` | Machine-readable summary + variance/population data envelope |
| `pc_coordinates_csv` | `tables/pc_coordinates.csv` | Per-sample PC coordinates + population label |
| `variance_csv` | `tables/variance_explained.csv` | Per-component variance explained + cumulative |
| `figure_png` | `figures/pca_composite.png` | 4-panel figure: PC1v2, PC2v3, PC1v3, scree plot |

## Important: what this skill actually computes (read before relying on it)

The upstream 1.x `SKILL.md` markets this skill as ancestry decomposition
**against the Simons Genome Diversity Project (SGDP)** — merging the cohort
VCF with a bundled 345-sample/164-population reference panel via PLINK,
normalising contigs, removing related individuals by IBD, and producing
panels that distinguish cohort samples (circles) from SGDP reference
samples (triangles) with confidence ellipses per region.

**None of that is in the shipped `ancestry_pca.py`.** The actual script:

- Never reads or references an SGDP reference panel (no such file exists
  anywhere in the upstream `ClawBio/` repo — it is not bundled, and no
  fetch step downloads it).
- Never invokes PLINK or bcftools (both are listed as `system_dependencies`
  in 1.x's frontmatter but neither is imported or shelled out to).
- Runs PCA (scikit-learn `PCA`, mean-imputed 0/1/2 genotype encoding) on
  **only the input cohort's own genotype matrix**, coloured by the
  population labels you supply.
- Produces panels PC1vPC2, PC2vPC3, PC1vPC3, and a scree plot — not the
  regional/confidence-ellipse or cohort-vs-reference panels the upstream
  prose describes.

This port is faithful to the **actual script's** logic (unchanged PCA math,
plotting, and report generation — see `scripts/ancestry_pca.py`), not to the
upstream marketing copy. If true SGDP-referenced ancestry projection is
needed, that is unimplemented work, not a missing file in this port: it
would require (1) obtaining/bundling an SGDP VCF (the real panel is
multi-GB — far too large to bundle; see Mallick et al. 2016 for the
canonical release), (2) a PLINK/bcftools merge-and-normalise step, and
(3) IBD-based relative filtering, as a genuine multi-step DAG addition
ahead of `compute_pca`. Flagging this explicitly rather than silently
downgrading the capability.

## Dependencies

- Python ≥ 3.9
- `numpy`, `pandas`, `scikit-learn`, `matplotlib` (see `environment.yml`)
- No PLINK/bcftools required — the shipped script never calls them despite
  1.x's frontmatter listing them as `system_dependencies` (see note above).
- `adjustText` is listed in 1.x's frontmatter but is never imported by
  `ancestry_pca.py`; omitted from `environment.yml` as dead weight.

## Run

```bash
clawbio start skills/claw_ancestry_pca \
  --input vcf=skills/claw_ancestry_pca/data/demo_populations.vcf \
  --input pop_map=skills/claw_ancestry_pca/data/demo_population_map.csv
clawbio next                 # -> compute_pca
clawbio open compute_pca     # prints the rendered command; run it yourself
clawbio done compute_pca \
  --output report_md=.clawbio-run/out/report.md \
  --output result_json=.clawbio-run/out/result.json \
  --output pc_coordinates_csv=.clawbio-run/out/tables/pc_coordinates.csv \
  --output variance_csv=.clawbio-run/out/tables/variance_explained.csv \
  --output figure_png=.clawbio-run/out/figures/pca_composite.png
clawbio bundle
```

## Demo fixture

`data/demo_populations.vcf` (126 KB, chr22, 500 biallelic SNPs, 50 samples
across AFR/AMR/EAS/EUR/SAS) + `data/demo_population_map.csv` (50 rows:
`sample_id,population,superpopulation,country`) — copied verbatim from the
1.x repo's `examples/demo_populations.vcf` / `examples/demo_population_map.csv`,
which the 1.x `--demo` flag pointed at. Runs the full pipeline with no
external downloads.
