# crispr_screen_triage

Deterministic CRISPR screen hit ranking from a local guide-level count table: validates required columns, computes guide-level log2 fold change, aggregates to gene-level median depletion, and scores/ranks genes by depletion + essentiality + druggability. Port of ClawBio 1.x [`crispr-screen-triage`](https://github.com/ClawBio/ClawBio/tree/main/skills/crispr-screen-triage).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
triage
```

One step. The 1.x script is a single deterministic CLI invocation — no network calls, no external annotation fetches (essentiality/druggability must already be columns in the input CSV) — so this is one step with five `emits`, not a fabricated multi-step DAG.

## Inputs

| Name | Required | Description |
|---|---|---|
| `input_file` | yes | Path to a guide-level CRISPR count CSV with columns `guide_id, gene, control_count, treatment_count, essentiality, druggability` |

## Outputs

| Emit | Description |
|---|---|
| `report_md` | Ranked Markdown report (`report.md`) |
| `result_json` | Machine-readable triage results (`result.json`) |
| `triaged_genes_csv` | Gene-level ranked table (`tables/triaged_genes.csv`) |
| `guide_metrics_csv` | Guide-level log2FC table (`tables/guide_metrics.csv`) |
| `commands_sh` | Script's own reproducibility trace (`reproducibility/commands.sh`), separate from `clawbio bundle`'s top-level `commands.sh` |

## Demo data

`data/demo_screen_counts.csv` — synthetic twelve-guide, six-gene screen (bundled fixture from 1.x). BRCA1 ranks as the top hit.

## Algorithm

- Guide depletion: `log2((treatment + 1) / (control + 1))`.
- Gene aggregation: median guide log2FC per gene (so one noisy guide can't dominate) plus mean essentiality/druggability.
- Score: `0.55 * max(0, -median_log2FC) + 0.25 * druggability + 0.20 * essentiality`.
- Priority: `high` requires score >= 1.35 and median log2FC <= -1.0; `medium` requires score >= 0.75; else `watch`.
- Non-goal: not a canonical statistical screen caller — no negative-binomial modeling, no copy-number correction, no Bayesian essentiality.

## Dependencies

Python 3.10+ standard library only. No `requests`, no Biopython, no conda env required beyond a Python interpreter.

## Run

```bash
clawbio start skills/crispr_screen_triage \
  --input input_file=skills/crispr_screen_triage/data/demo_screen_counts.csv

clawbio next                # -> triage
clawbio open triage         # prints the rendered command; run it
clawbio done triage \
  --output report_md=<out>/report.md \
  --output result_json=<out>/result.json \
  --output triaged_genes_csv=<out>/tables/triaged_genes.csv \
  --output guide_metrics_csv=<out>/tables/guide_metrics.csv \
  --output commands_sh=<out>/reproducibility/commands.sh

clawbio bundle
```
