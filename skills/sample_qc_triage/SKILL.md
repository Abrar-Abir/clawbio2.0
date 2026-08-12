# sample_qc_triage

Deterministic multi-sample QC triage from a local sample-level metrics table: validates required columns, checks optional sex/fingerprint identity signals, and flags samples for low complexity, contamination, and batch-shift outliers. Port of ClawBio 1.x [`sample-qc-triage`](https://github.com/ClawBio/ClawBio/tree/main/skills/sample-qc-triage).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
triage
```

One step. The 1.x script is a single deterministic CLI invocation — no network calls, no realignment, no canonical contamination/kinship tools (VerifyBamID, Conpair, Somalier, PLINK IBD are explicitly out of scope) — so this is one step with four `emits`, not a fabricated multi-step DAG.

## Inputs

| Name | Required | Description |
|---|---|---|
| `input_file` | yes | Path to a sample-level QC metrics CSV with columns `sample_id, batch, total_reads, mapped_pct, duplicate_pct, mitochondrial_pct, contamination_pct, complexity_score`; optional `expected_sex, observed_sex, fingerprint_match_pct` |

## Outputs

| Emit | Description |
|---|---|
| `report_md` | Per-sample Markdown report (`report.md`) |
| `result_json` | Machine-readable sample flags (`result.json`) |
| `sample_flags_csv` | Per-sample flags table (`tables/sample_flags.csv`) |
| `commands_sh` | Script's own reproducibility trace (`reproducibility/commands.sh`), separate from `clawbio bundle`'s top-level `commands.sh` |

## Demo data

`data/demo_qc_metrics.csv` — synthetic five-sample QC table (bundled fixture from 1.x). `CB_QC_005` is the marquee flagged sample (sex mismatch, batch shift).

## Algorithm

- **Sex mismatch**: optional `expected_sex` and `observed_sex` differ after case normalization (ignoring `unknown`/`na`).
- **Identity mismatch**: optional `fingerprint_match_pct < 95`.
- **Low complexity**: `complexity_score < 0.60` or `duplicate_pct > 35`.
- **Contamination**: `contamination_pct > 5`.
- **Batch shift**: read-depth median-absolute-deviation z-like score `> 2.5`, or `mapped_pct < 80`, or `mitochondrial_pct > 15`.
- **Mapping drop**: fallback flag when no other issue fired but `mapped_pct < 90`.
- Dominant issue is the first flag raised (evaluation order above); a sample is `flagged` if any issue fired, else `pass`.
- Non-goal: not a canonical statistical QC tool — no VerifyBamID/Conpair-grade contamination estimation, no PLINK IBD kinship, no SNP fingerprint barcoding. Operational thresholds only, not clinical claims.

## Dependencies

Python 3.10+ standard library only. No `requests`, no Biopython, no conda env required beyond a Python interpreter.

## Run

```bash
clawbio start skills/sample_qc_triage \
  --input input_file=skills/sample_qc_triage/data/demo_qc_metrics.csv

clawbio next                # -> triage
clawbio open triage         # prints the rendered command; run it
clawbio done triage \
  --output report_md=<out>/report.md \
  --output result_json=<out>/result.json \
  --output sample_flags_csv=<out>/tables/sample_flags.csv \
  --output commands_sh=<out>/reproducibility/commands.sh

clawbio bundle
```
