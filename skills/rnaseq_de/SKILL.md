# rnaseq_de

Differential expression for bulk / pseudo-bulk RNA-seq count matrices: QC, PCA, and contrast testing (DESeq2/PyDESeq2 or a stdlib-only "simple" backend) in one pass. Port of ClawBio 1.x [`rnaseq-de`](https://github.com/ClawBio/ClawBio/tree/main/skills/rnaseq-de).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
differential_expression
```

Single step. The 1.x `rnaseq_de.py` entrypoint runs QC, low-count filtering,
CPM/log1p normalization, PCA, and contrast testing as one script invocation —
it doesn't expose these as separately re-runnable stages, so this port keeps
it as one step with eight `emits` rather than inventing a fan-out DAG the
underlying tool doesn't support.

## Inputs

| Name | Required | Description |
|---|---|---|
| `counts` | yes | Path to count matrix (`.csv`/`.tsv`): rows = genes, columns = samples, first column = gene id |
| `metadata` | yes | Path to sample metadata (`.csv`/`.tsv`), one row per sample, must include `sample_id` |
| `formula` | yes | Design formula, e.g. `~ batch + condition` |
| `contrast` | yes | `factor,numerator,denominator`, e.g. `condition,treated,control` |
| `backend` | yes | `auto` \| `pydeseq2` \| `simple`. `auto` uses PyDESeq2 if installed, else falls back to the dependency-light Welch's-t "simple" backend. `simple` forces the fallback (no `pydeseq2` install required). |

## Outputs (emits)

| Emit | Path under `{out}` | Description |
|---|---|---|
| `report_md` | `report.md` | Markdown summary report |
| `qc_summary_csv` | `tables/qc_summary.csv` | Per-sample library size + detected genes |
| `normalized_counts_csv` | `tables/normalized_counts.csv` | CPM log1p-normalized, filtered matrix |
| `de_results_csv` | `tables/de_results.csv` | Per-gene baseMean, log2FoldChange, pvalue, padj |
| `pca_png` | `figures/pca.png` | Pre-DE PCA plot |
| `volcano_png` | `figures/volcano.png` | Volcano plot |
| `ma_plot_png` | `figures/ma_plot.png` | MA plot |
| `result_json` | `result.json` | Machine-readable summary envelope |

The script also writes its own `reproducibility/` subdirectory
(`commands.sh`, `environment.yml`, `checksums.sha256`) inside `{out}` — this
is 1.x behavior kept as-is; it's redundant with (not a replacement for)
`clawbio bundle`'s run-level bundle.

## Dependencies

Python >= 3.10 plus `pandas`, `numpy`, `scipy`, `matplotlib`, `scikit-learn`
(required — QC/PCA/plotting/the `simple` backend all need these).
`pydeseq2` is optional: only needed for `--backend pydeseq2`/`auto`'s
preferred path; `--backend simple` never imports it. See
[environment.yml](environment.yml).

## Demo fixtures

`examples/demo_counts.csv` + `examples/demo_metadata.csv` — 10 genes x 6
samples (3 control / 3 treated, 2 batches), copied verbatim from the 1.x
skill's bundled example. Small enough to ship in-repo; no external download
needed.

## Run

```bash
clawbio start skills/rnaseq_de \
  --input counts=skills/rnaseq_de/examples/demo_counts.csv \
  --input metadata=skills/rnaseq_de/examples/demo_metadata.csv \
  --input formula="~ batch + condition" \
  --input contrast="condition,treated,control" \
  --input backend=simple

clawbio next                          # -> differential_expression
clawbio open differential_expression
# (run the printed command)
clawbio done differential_expression \
  --output report_md=.clawbio-run/out/report.md \
  --output qc_summary_csv=.clawbio-run/out/tables/qc_summary.csv \
  --output normalized_counts_csv=.clawbio-run/out/tables/normalized_counts.csv \
  --output de_results_csv=.clawbio-run/out/tables/de_results.csv \
  --output pca_png=.clawbio-run/out/figures/pca.png \
  --output volcano_png=.clawbio-run/out/figures/volcano.png \
  --output ma_plot_png=.clawbio-run/out/figures/ma_plot.png \
  --output result_json=.clawbio-run/out/result.json

clawbio bundle
```
