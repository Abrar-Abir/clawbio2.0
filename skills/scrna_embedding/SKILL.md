# scrna_embedding

Local scVI/scANVI-based single-cell latent embedding and batch-aware integration from raw-count `.h5ad` or 10x Matrix Market input, with stable integrated AnnData export for downstream latent analysis. Port of ClawBio 1.x [`scrna-embedding`](https://github.com/ClawBio/ClawBio/tree/main/skills/scrna-embedding).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
embed
```

One step. `scripts/scrna_embedding.py` does QC filtering, HVG selection,
scVI (optionally scANVI) training, latent neighbors/UMAP, and writes
`report.md`, `result.json`, `integrated.h5ad`, `tables/latent_embeddings.csv`,
and `figures/umap_scvi_latent.png` into `{out}`. When `batch_key` is set it
also writes `figures/umap_scvi_batch.png` and
`tables/batch_mixing_metrics.csv` — those two are real files on disk but are
**not** declared `emits` (see "Why only 5 emits" below), so `clawbio done`
does not need `--output` for them.

There is no fan-out here: unlike `gwas_lookup`'s federated-lookup DAG, scVI
training is one inherently sequential model fit — QC → HVG → train → project
→ export is a single unit of work with one script invocation, so a single
step is the correct DAG shape (per the task brief: "almost certainly a
single-step pipeline," confirmed by reading `scrna_embedding.py`: `run_pipeline()`
is one linear function with no independently re-runnable phase boundaries).

### Why only 5 emits, and why every input is `required: true`

`pipeline.yaml` step definitions have exactly one fixed `command_template` —
no `if`/`when`, no optional placeholders. Two branch points in the original
1.x CLI don't fit that:

1. **Demo vs. real input** (`--demo` flag vs. `--input path`) — both must
   resolve through the same `{input}` placeholder. The literal sentinel
   value `demo` passed as `--input demo` triggers demo mode; the script's
   `_resolve_sentinels()` translates it back to `--demo` internally.
2. **Optional `--batch-key` / `--labels-key` / `--unlabeled-category` /
   `--layer`** — each must always resolve to *something*. The sentinel
   `none` means "unset"; the script maps it back to `None`.

Because every placeholder in the one `command_template` must always resolve,
every pipeline input here is `required: true` — the agent always passes a
value, using the sentinels above to mean "off." This is a deliberate
trade-off for staying inside a single static command_template rather than
inventing new YAML conditionals (`optional-steps-proposal.md` covers a
different kind of branching — optional *steps* — and is intentionally not
reused here since this DAG has no reason to add a second step).

Batch/label diagnostics (`umap_scvi_batch.png`, `batch_mixing_metrics.csv`)
are real outputs when `batch_key` is set, but declaring them as `emits`
would make them mandatory `--output` keys on every `done` call, including
runs where `batch_key=none` and the files were never produced. So they're
intentionally left off `emits` — always-produced artifacts only are tracked
by `clawbio`; batch diagnostics are documented here but not
reproducibility-hashed by the pipeline.

QC/training hyperparameters (`min_genes`, `min_cells`, `max_mt_pct`,
`n_top_hvg`, `latent_dim`, `max_epochs`, `n_neighbors`, `random_state`,
`accelerator`) are **not** exposed as pipeline inputs — the script keeps its
original argparse defaults (200 / 3 / 20.0 / 2000 / 10 / 20 / 15 / 0 / auto).
To override them, invoke `scripts/scrna_embedding.py` directly (see
"Direct invocation" below) instead of through `clawbio open`.

## Inputs

| Name | Required | Description |
|---|---|---|
| `input` | yes | Path to raw-count `.h5ad`, `matrix.mtx(.gz)`, or a 10x Matrix Market directory. Pass the literal value `demo` to run synthetic demo data instead of a real file. |
| `method` | yes | `scvi` or `scanvi`. `scanvi` requires `labels_key` and `unlabeled_category` to be set (not `none`). |
| `batch_key` | yes | obs column for batch-aware integration, or the literal `none` to disable. |
| `labels_key` | yes | obs column with labels for scANVI, or the literal `none`. Required (not `none`) when `method=scanvi`; must be `none` when `method=scvi`. |
| `unlabeled_category` | yes | Category value marking unlabeled cells for scANVI, or the literal `none`. Same scvi/scanvi constraint as `labels_key`. |
| `layer` | yes | Raw-count `.h5ad` layer to use in place of `X`, or the literal `none`. Only valid for `.h5ad` input. |

## Outputs (`emits`)

| Emit | File (relative to `{out}`) |
|---|---|
| `report_md` | `report.md` |
| `result_json` | `result.json` |
| `integrated_h5ad` | `integrated.h5ad` (`obsm["X_scvi"]`, log-normalized `X`, raw counts in `layers["counts"]`) |
| `latent_embeddings_csv` | `tables/latent_embeddings.csv` |
| `umap_latent_png` | `figures/umap_scvi_latent.png` |

Not tracked as `emits` (produced only when `batch_key != none`, see above):
`figures/umap_scvi_batch.png`, `tables/batch_mixing_metrics.csv`.

## Dependencies

**Required**: `scanpy`, `anndata`, `scikit-learn`, `matplotlib`, `leidenalg`,
`python-igraph`, `torch`, `scvi-tools` (pulls in `pytorch-lightning`, `numba`,
etc. — see `environment.yml`).

`torch` and `scvi-tools` are the heavy items: install weight is roughly
100–700MB depending on platform (CPU-only wheel on macOS arm64 installed in
~35s / ~150MB of downloads in this port's validation run; CUDA wheels on
Linux are considerably larger). No GPU is required — `--accelerator auto`
(the script default) falls back to CPU automatically, and demo-scale runs
(216 synthetic cells, `--max-epochs 20`) train in seconds on CPU. GPU only
matters for real datasets with tens of thousands of cells or more.

Install: `pip install scanpy anndata scikit-learn matplotlib leidenalg
python-igraph torch scvi-tools` (or `environment.yml` via conda/mamba).

No bundled fixture data ships with this port — `--input demo` synthesizes a
deterministic 216-cell, 2-batch, 3-cluster raw-count AnnData in-process
(`build_demo_adata` in `scripts/scrna_embedding.py`), matching 1.x's own
demo mode, which never shipped a data file either.

## Run

```bash
clawbio start skills/scrna_embedding \
  --input input=demo --input method=scvi \
  --input batch_key=none --input labels_key=none \
  --input unlabeled_category=none --input layer=none

clawbio next                 # -> embed
clawbio open embed           # prints the rendered command; run it yourself
clawbio done embed \
  --output report_md=<out>/report.md \
  --output result_json=<out>/result.json \
  --output integrated_h5ad=<out>/integrated.h5ad \
  --output latent_embeddings_csv=<out>/tables/latent_embeddings.csv \
  --output umap_latent_png=<out>/figures/umap_scvi_latent.png

clawbio bundle
```

Batch-aware demo run: same as above but `--input batch_key=demo_batch`
(the synthetic demo data ships a `demo_batch` obs column).

### Direct invocation

To override QC/training hyperparameters that aren't exposed as pipeline
inputs, call the script directly (outside the `clawbio` loop — its outputs
then won't be tracked in `state.json`):

```bash
python3 skills/scrna_embedding/scripts/scrna_embedding.py \
  --demo --output /tmp/scrna_out --method scanvi \
  --labels-key demo_truth --unlabeled-category Unknown \
  --latent-dim 20 --max-epochs 50
```
