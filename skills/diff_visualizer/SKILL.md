# diff_visualizer

Downstream visualisation and reporting for bulk RNA-seq differential expression results: volcano, MA, top-gene bar, effect-bubble, and gene-metrics figures, plus an optional counts+metadata expression heatmap, packaged into `report.md`/`report.html`/`result.json`. Port of ClawBio 1.x [`diff-visualizer`](https://github.com/ClawBio/ClawBio/tree/main/skills/diff-visualizer).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
visualize
```

Single step, eleven emits. The 1.x `diff_visualizer.py` entrypoint is one
coherent CLI invocation (parse input → validate → render figures → write
report/result.json/reproducibility files) — it doesn't expose separately
re-runnable stages, so this port keeps it as one step with multiple `emits`
rather than inventing a fan-out DAG the underlying tool doesn't support (the
same pattern as `rnaseq_de` and `claw_ancestry_pca`).

## Scope: this pipeline drives bulk mode only

The 1.x script also has `--mode scrna` (contrast/within-cluster/marker
volcano and ranking-bar plots, with optional AnnData-based dotplot/heatmap/
UMAP enhancement). That branching is legitimately internal to the script —
CLAUDE.md's rule is exactly "if a step needs branching logic, write a Python
script and make that script the step body," which is already true here.

The problem is one level up: `--mode bulk` and `--mode scrna` don't just
change *values* inside a fixed file set the way `rnaseq_de`'s `--backend`
does — they change *which files get written at all* (`volcano.png` vs.
`contrast_volcano.png`, `tables/top_genes.csv` vs. `tables/top_markers.csv`,
etc.), and which scRNA table variant is supplied (contrast /
within-cluster / markers) branches the file set again within scRNA mode
itself. `pipeline.yaml` v1 requires one fixed `emits` list per step with no
`if:`/`when:` to pick between file sets (see `pipeline-schema.md`,
"Forbidden in v1"), and `clawbio done --output` requires the supplied keys
to match that fixed list exactly. Bulk mode is the one path whose output-file
set is invariant given a fixed set of required inputs (see "Inputs" below),
so it's the only mode this `pipeline.yaml` can honestly commit to without
inventing a conditional the schema forbids.

scRNA mode is not deleted or degraded — the ported `scripts/diff_visualizer.py`
still implements it byte-for-byte (see the file's module docstring for the
adaptation notes; the visualisation/reporting logic is unchanged from 1.x).
It just isn't wired into `pipeline.yaml`. Invoke it directly, outside the
`clawbio` DAG, the same way you'd invoke any script:

```bash
python3 skills/diff_visualizer/scripts/diff_visualizer.py \
  --mode scrna --input skills/diff_visualizer/examples/demo_scrna_contrast.csv \
  --output /tmp/diffviz_scrna_demo
# optional: --adata cells.h5ad (requires anndata/scanpy — see environment.yml)
```

## Inputs

| Name | Required | Description |
|---|---|---|
| `de_results` | yes | Bulk DE results table (`.csv`/`.tsv`) with `gene`, `log2FoldChange`, and `padj` or `pvalue` columns — e.g. `rnaseq_de`'s `de_results_csv` output. A `baseMean` column is expected (matches `rnaseq_de`'s output shape) so the MA plot always renders; without it the script would silently skip that figure, which would break the fixed `emits` contract below. |
| `counts` | yes | Bulk counts matrix (`.csv`/`.tsv`): rows = genes, columns = samples, first column = gene id — e.g. `rnaseq_de`'s input `counts`. |
| `metadata` | yes | Sample metadata (`.csv`/`.tsv`) with a `sample_id` column matching the counts matrix's sample columns — e.g. `rnaseq_de`'s input `metadata`. |

`counts` and `metadata` are optional flags in the 1.x script (heatmap
enrichment only happens if both are given and the samples line up); made
required here for the same reason `claw_ancestry_pca` made `pop_map`
required — `pipeline.yaml` has no optional-input/fallback mechanism, and
without them `top_genes_heatmap_png` wouldn't be a file that's guaranteed to
exist for `done --output` to point at.

## Outputs (emits)

| Emit | Path under `{out}` | Description |
|---|---|---|
| `report_md` | `report.md` | Markdown report: summary, top-features table, figure gallery, notes |
| `report_html` | `report.html` | Self-contained HTML report with an embedded figure gallery (figures inlined as base64 data URIs) |
| `result_json` | `result.json` | Machine-readable summary + top-features envelope |
| `top_genes_csv` | `tables/top_genes.csv` | Top genes by significance/effect size |
| `significant_genes_csv` | `tables/significant_genes.csv` | Genes passing the padj/log2FC thresholds |
| `volcano_png` | `figures/volcano.png` | log2FC vs. -log10(padj), coloured by direction |
| `top_genes_bar_png` | `figures/top_genes_bar.png` | Horizontal bar chart of top genes' log2FC |
| `effect_bubble_png` | `figures/effect_bubble.png` | Volcano variant sized by baseMean |
| `gene_metrics_heatmap_png` | `figures/gene_metrics_heatmap.png` | Three-panel effect-size / significance / mean-expression strip plot |
| `ma_plot_png` | `figures/ma_plot.png` | log2FC vs. log10(baseMean); requires `baseMean` in `de_results` |
| `top_genes_heatmap_png` | `figures/top_genes_heatmap.png` | z-scored logCPM heatmap of top genes across samples, from `counts`+`metadata` |

The script also opportunistically writes `figures/mean_expression_comparison.png`
when `metadata`'s inferred group column resolves to exactly two groups — this
happens for the bundled demo (`control`/`treated`) but is a genuine
data-value-dependent branch (not just input-presence), so it is **not**
declared as a pipeline emit; treat it as a bonus file if present, and don't
script around its absence. The script also writes its own
`reproducibility/` subdirectory (`commands.sh`, `environment.yml`,
`checksums.sha256`) inside `{out}` — 1.x behavior kept as-is, same as
`rnaseq_de`; it's redundant with (not a replacement for) `clawbio bundle`'s
run-level bundle.

## Dependencies

Python >= 3.10 plus `pandas`, `numpy`, `matplotlib` (required — the bulk-mode
DAG this pipeline.yaml drives needs only these). `anndata`/`scanpy` are
optional and only needed for `--mode scrna --adata ...`'s AnnData enhancement
path when invoking the script directly outside this DAG. See
[environment.yml](environment.yml).

## Chaining with `rnaseq_de`

This skill is designed to consume `rnaseq_de`'s outputs directly: its
`de_results_csv`, and the same `counts`/`metadata` inputs `rnaseq_de` was
given, map straight onto this skill's `de_results`/`counts`/`metadata`
inputs. There is no cross-skill dependency encoded in either `pipeline.yaml`
— each skill's `pipeline.yaml` is self-contained per `CLAUDE.md`; chaining is
a documented, agent-driven pattern (start `rnaseq_de`, bundle it, then start
`diff_visualizer` pointed at its outputs), not a YAML feature.

## Demo fixtures

`examples/demo_bulk_de_results.csv` (10 genes, with `baseMean`),
`examples/demo_bulk_counts.csv` (10 genes x 6 samples, 3 control / 3
treated), `examples/demo_bulk_metadata.csv` (`sample_id`, `condition`,
`batch`) — copied verbatim from the 1.x skill's bundled `examples/`, which
its `--demo` flag pointed at. `examples/demo_scrna_contrast.csv` and
`examples/demo_scrna_markers.csv` are also copied (unused by this
`pipeline.yaml`) so the script's own `--demo --mode scrna` path still works
when invoked directly, per the Scope section above.

## Run

```bash
clawbio start skills/diff_visualizer \
  --input de_results=skills/diff_visualizer/examples/demo_bulk_de_results.csv \
  --input counts=skills/diff_visualizer/examples/demo_bulk_counts.csv \
  --input metadata=skills/diff_visualizer/examples/demo_bulk_metadata.csv

clawbio next                 # -> visualize
clawbio open visualize       # prints the rendered command; run it yourself
clawbio done visualize \
  --output report_md=.clawbio-run/out/report.md \
  --output report_html=.clawbio-run/out/report.html \
  --output result_json=.clawbio-run/out/result.json \
  --output top_genes_csv=.clawbio-run/out/tables/top_genes.csv \
  --output significant_genes_csv=.clawbio-run/out/tables/significant_genes.csv \
  --output volcano_png=.clawbio-run/out/figures/volcano.png \
  --output top_genes_bar_png=.clawbio-run/out/figures/top_genes_bar.png \
  --output effect_bubble_png=.clawbio-run/out/figures/effect_bubble.png \
  --output gene_metrics_heatmap_png=.clawbio-run/out/figures/gene_metrics_heatmap.png \
  --output ma_plot_png=.clawbio-run/out/figures/ma_plot.png \
  --output top_genes_heatmap_png=.clawbio-run/out/figures/top_genes_heatmap.png

clawbio bundle
```
