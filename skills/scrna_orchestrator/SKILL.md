# scrna_orchestrator

Local Scanpy single-cell RNA-seq pipeline: QC filtering, optional Scrublet doublet detection, normalization/HVG selection, Leiden clustering, Wilcoxon marker discovery, and optional local CellTypist cluster annotation. Port of ClawBio 1.x [`scrna-orchestrator`](https://github.com/ClawBio/ClawBio/tree/main/skills/scrna-orchestrator).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
qc_filter
└─ detect_doublets (optional)
   └─ preprocess
      └─ cluster
         └─ find_markers
            ├─ annotate_celltypist (optional)
            └─ report
```

7 steps, linear with two `optional: true` branch points. `detect_doublets` and
`annotate_celltypist` may be skipped via `clawbio skip <id> --reason "..."`.
Downstream steps that only *benefit from* (rather than strictly need) an
optional step's output declare `prereqs` on it for DAG ordering only — no
`requires` gate — so skipping never blocks the rest of the run:

| Downstream step | Dependency on optional step | Why |
|---|---|---|
| `preprocess` → `detect_doublets` | `prereqs` only | Doublet removal is a legitimate, commonly-skipped choice (sorted single-cell protocols, negligible doublet rates). The data is still scientifically valid without it — just includes some predicted doublets. `preprocess`'s real data gate (`requires: {qc_filtered_h5ad: present}`) points at the non-optional `qc_filter` step instead. `preprocess.py` opportunistically looks for a sibling `doublet_filtered.h5ad` next to its mandatory input and prefers it when present — the branch lives in Python, not YAML. |
| `report` → `annotate_celltypist` | `prereqs` only | CellTypist labels are a putative add-on, not core output. `report.py` looks for a sibling `cluster_annotations.csv`/`annotation_info.json` and renders a "not enabled for this run" section when absent. |

No downstream step declares `requires` on `doublet_filtered_h5ad`,
`doublet_summary_json`, `cluster_annotations_csv`, or `annotation_info_json` —
doing so would block that step (and everything after it) forever the moment
its upstream optional step is skipped, per the `optional`/`skip` semantics in
[USAGE.md](../../USAGE.md).

## Inputs

| Name | Required | Description |
|---|---|---|
| `input_h5ad` | yes | Raw-count `.h5ad` path (integer counts, no prior `neighbors`/`pca`/`umap` in `.uns`). Repo ships `data/demo_pbmc_small.h5ad`, a small deterministic synthetic fixture (240 cells × 480 genes, 3 marker-gene-enriched clusters, MT genes for QC). |

10x Matrix Market input (`matrix.mtx(.gz)` + `barcodes.tsv(.gz)` +
`features.tsv(.gz)`/`genes.tsv(.gz)`, or the containing directory) is also
supported by `scripts/qc_filter.py` — pass its path as `input_h5ad`.

## Optional steps

Two steps carry `optional: true` in `pipeline.yaml`. Both mirror a real
`--doublet-method none` / `--annotate none` choice in the 1.x CLI — the
optional-step-and-skip mechanism *is* that choice, expressed as a DAG
transition instead of a flag.

- **`detect_doublets`** — Scrublet doublet detection on QC-filtered raw
  counts, removing predicted doublets before normalization/clustering. Skip
  it when the input is already doublet-depleted (sorted single-cell
  protocols like Smart-seq2 plate-based sorting), when the expected doublet
  rate is negligible for the loading density used, or when `scrublet` isn't
  installed.
- **`annotate_celltypist`** — local CellTypist annotation aggregated to
  cluster-level putative labels. Requires a **pre-downloaded** local model
  (runtime downloads are intentionally disabled, matching the source skill's
  safety posture — see `scripts/annotate_celltypist.py`). Skip it when no
  local model is installed, the tissue isn't immune/CellTypist-covered, or
  you only need unsupervised clusters + markers.

Concretely, once `clawbio next` reports one of these as ready:

```bash
clawbio skip detect_doublets --reason "PBMC demo fixture is synthetic; no realistic doublet signal to detect"
# ... or ...
clawbio skip annotate_celltypist --reason "no local CellTypist model installed"
```

`clawbio skip` only works while the step is `pending` (its own prereqs met,
not yet opened) — a `blocked` step must be unblocked first. `clawbio bundle`
accepts a run where every step is `done` or `skipped`; `commands.sh` omits
skipped steps' commands and lists them in a trailing
`# skipped: <id> (reason: ...)` comment block instead.

## Dependencies

**Required**: `scanpy>=1.10`, `anndata>=0.10`, `scipy`, `numpy`, `pandas`, `matplotlib`, `leidenalg`, `python-igraph`.
**Optional**: `scrublet` (`detect_doublets`), `celltypist` + a locally installed model (`annotate_celltypist`).
See [environment.yml](environment.yml).

## Run

Full path — every step completed, no skips:

```bash
clawbio start skills/scrna_orchestrator --input input_h5ad=skills/scrna_orchestrator/data/demo_pbmc_small.h5ad
clawbio next                    # -> qc_filter
clawbio open qc_filter && <run the printed command> && clawbio done qc_filter --output qc_filtered_h5ad=... --output qc_stats_json=...
clawbio next                    # -> detect_doublets
clawbio open detect_doublets && <run> && clawbio done detect_doublets --output doublet_filtered_h5ad=... --output doublet_summary_json=...
clawbio next                    # -> preprocess
clawbio open preprocess && <run> && clawbio done preprocess --output normalized_h5ad=... --output hvg_h5ad=... --output preprocess_summary_json=...
clawbio next                    # -> cluster
clawbio open cluster && <run> && clawbio done cluster --output clustered_h5ad=... --output cluster_summary_json=...
clawbio next                    # -> find_markers
clawbio open find_markers && <run> && clawbio done find_markers --output markers_h5ad=... --output markers_top_csv=... --output markers_all_csv=... --output cluster_summary_csv=...
clawbio next                    # -> annotate_celltypist
clawbio open annotate_celltypist && <run> && clawbio done annotate_celltypist --output cluster_annotations_csv=... --output annotation_info_json=...
clawbio next                    # -> report
clawbio open report && <run> && clawbio done report --output report_md=... --output result_json=...
clawbio bundle
```

Skip path — skip both optional steps:

```bash
clawbio start skills/scrna_orchestrator --input input_h5ad=skills/scrna_orchestrator/data/demo_pbmc_small.h5ad
clawbio next                    # -> qc_filter
clawbio open qc_filter && <run> && clawbio done qc_filter --output qc_filtered_h5ad=... --output qc_stats_json=...
clawbio next                    # -> detect_doublets
clawbio skip detect_doublets --reason "synthetic demo fixture; no doublet signal to detect"
clawbio next                    # -> preprocess (unblocked: prereqs-only dependency on detect_doublets)
clawbio open preprocess && <run> && clawbio done preprocess --output normalized_h5ad=... --output hvg_h5ad=... --output preprocess_summary_json=...
clawbio next                    # -> cluster
clawbio open cluster && <run> && clawbio done cluster --output clustered_h5ad=... --output cluster_summary_json=...
clawbio next                    # -> find_markers
clawbio open find_markers && <run> && clawbio done find_markers --output markers_h5ad=... --output markers_top_csv=... --output markers_all_csv=... --output cluster_summary_csv=...
clawbio next                    # -> annotate_celltypist
clawbio skip annotate_celltypist --reason "no local CellTypist model installed"
clawbio next                    # -> report (unblocked: prereqs-only dependency on annotate_celltypist)
clawbio open report && <run> && clawbio done report --output report_md=... --output result_json=...
clawbio bundle                  # commands.sh omits detect_doublets/annotate_celltypist,
                                 # lists them under "# skipped: ..." instead
```

## Output

`report.md`, `result.json`, `figures/{qc_violin,umap_leiden,marker_dotplot}.png`,
and `tables/{cluster_summary,markers_top}.csv` (plus `doublet_summary.csv` /
`cluster_annotations.csv` when the corresponding optional step ran), written
by the `report` step into `.clawbio-run/out/`.

## Scope note

The 1.x skill also supports dataset-level and within-cluster pairwise
contrastive marker analysis (`--contrast-groupby`/`--contrast-scope`) and a
latent-downstream mode recovering raw counts from an `integrated.h5ad`'s
`layers["counts"]`. This 2.0 port keeps the core DAG (QC → optional doublets
→ cluster → markers → optional annotation → report) and the `cluster` step's
`--use-rep auto|none|<obsm key>` latent-representation switch (falls back to
PCA when no `X_scvi` embedding is present, which is what the bundled demo
exercises); the contrastive-marker and full embedding-contract/counts-recovery
machinery is left for a future port.
