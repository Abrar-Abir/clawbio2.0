# analyze_fasta

Single-FASTA inspection: auto-detects nucleotide vs protein and computes Biopython-based sequence metrics (GC content, ORFs, molecular weight, isoelectric point, GRAVY, secondary-structure fractions) into a Markdown report plus structured JSON. Port of ClawBio 1.x [`analyze-fasta`](https://github.com/ClawBio/ClawBio/tree/main/skills/analyze-fasta).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
analyze
```

Single step, three emits. Type detection (nucleotide vs protein, >=85% ACGTUN ratio over the first 500 chars of the first record) and metric selection happen inside `scripts/analyze_fasta.py`, not in the pipeline — there is no branching to express in YAML.

## Inputs

| Name | Required | Description |
|---|---|---|
| `fasta_path` | yes | Path to a single FASTA file (nucleotide or protein), e.g. `.fasta`/`.fa`/`.fna`/`.faa` |

## Outputs

| Emit | Producer | Description |
|---|---|---|
| `report_md` | `analyze` | Markdown report — summary table, per-sequence metrics, disclaimer |
| `result_json` | `analyze` | Machine-readable analysis results (sequence type, per-record metrics, summary) |
| `report_html` | `analyze` | Standalone HTML rendering of the same report, for human inspection only |

The script also writes a `reproducibility/` subdirectory (`commands.sh` + `run.json`) alongside the three declared emits — a holdover from the 1.x standalone convention. It is not declared as a pipeline emit because ClawBio 2.0's own `clawbio bundle` is the authoritative reproducibility record for this run; downstream steps should not depend on it.

## Dependencies

- Python >= 3.10
- `biopython` >= 1.80 (parsing, `gc_fraction`, `molecular_weight`, `ProteinAnalysis`)

No network calls — everything runs against the local input file.

## Demo data

`data/demo_nucleotide.fasta` — synthetic ~720 bp nucleotide sequence with one ORF (CC0, no real organism).
`data/demo_protein.fasta` — synthetic ~120 aa protein sequence (CC0, no real organism).

## Run

```bash
clawbio start skills/analyze_fasta --input fasta_path=skills/analyze_fasta/data/demo_nucleotide.fasta
clawbio next                        # -> analyze
clawbio open analyze
# (run the printed command)
clawbio done analyze \
  --output report_md=.clawbio-run/work/analyze/report.md \
  --output result_json=.clawbio-run/work/analyze/result.json \
  --output report_html=.clawbio-run/work/analyze/report.html
clawbio bundle
```

## Gotchas (carried over from 1.x)

- GC content alone is a weak signal for organism identity — report it as a number, not a species guess.
- The ORF finder is naive (start/stop scan, no Kozak/Shine-Dalgarno validation). Frame ORFs as candidates, never confirmed genes.
- Sequences with >50% Ns abort with an error rather than degrading silently — do not bypass that with a best-effort fallback.
- Type detection uses only the first record; a FASTA that mixes nucleotide and protein records should be split by the user rather than analyzed as one file.
