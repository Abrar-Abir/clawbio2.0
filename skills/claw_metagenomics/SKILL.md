# claw_metagenomics

Shotgun metagenomics profiling: Kraken2/Bracken taxonomy, RGI/CARD resistome with WHO-priority-pathogen classification, and HUMAnN3 functional pathway profiling, fanning in to publication-quality figures and a unified report. Port of ClawBio 1.x [`claw-metagenomics`](https://github.com/ClawBio/ClawBio/tree/main/skills/claw-metagenomics).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
taxonomy (Kraken2 + Bracken)  ─┐
resistome (RGI/CARD + WHO)    ─┼─> figures ─> report
functional (HUMAnN3)          ─┘             ^
                                              |
                        (functional feeds report directly;
                         it doesn't gate figures — no
                         functional-pathway figure exists)
```

5 steps. `taxonomy`, `resistome`, and `functional` take raw reads directly and don't depend on each other — in the 1.x script these are three independently invoked stages (separate CLI argument groups, separate external tools, separate failure modes), not one monolithic call, so they're modeled as three parallel steps rather than fabricated as one. `figures` fans in on `taxonomy` + `resistome` (the two steps with plots). `report` fans in on all four preceding steps, mirroring `gwas_lookup`'s `resolve → [parallel fetches] → merge → report` shape.

Note on fidelity: 1.x's SKILL.md prose claims a 4th figure (Shannon/Simpson/Pielou alpha-diversity panel) and diversity-index calculations. The actual `metagenomics_profiler.py` never implements them (no `shannon`/`simpson`/`pielou` code anywhere in the source). This port implements exactly what the source script does — 3 figures, no diversity indices — rather than porting the aspirational claim.

## Inputs

| Name | Required | Description |
|---|---|---|
| `r1` | yes | Forward reads FASTQ (`.fastq`/`.fastq.gz`), or the bundled `data/demo_R1.fastq.gz` fixture to select demo mode |
| `r2` | yes | Reverse reads FASTQ, or `data/demo_R2.fastq.gz` |
| `kraken2_db` | yes | Path to a Kraken2 database (Standard-8 / PlusPF), or the literal string `demo` (ignored when `r1`/`r2` are the demo fixtures) |
| `humann_db` | yes | Path to HUMAnN3 databases (ChocoPhlAn + UniRef90), or `skip` to skip functional profiling gracefully, or `demo` for demo runs |

Single/interleaved-FASTQ mode (1.x's `--input` flag, an alternative to `--r1`/`--r2`) is not exposed in this DAG — paired R1+R2 is the only mode wired up, keeping `command_template` static (no conditional args). All four inputs are `required: true` because `pipeline.yaml` has no per-run default values — any input referenced in a `command_template` must be supplied at `clawbio start`, even when its value is a sentinel like `demo`/`skip` for a run that doesn't need it.

## Demo mode

Cache-first-by-filename, decided in Python per stage (`scripts/common.py:is_demo_input`), not via a separate CLI flag or YAML branch: if `r1`/`r2` are exactly the bundled `data/demo_R1.fastq.gz` / `data/demo_R2.fastq.gz` fixtures (two-read placeholder FASTQs, ~80 bytes each — content is irrelevant, only the filename is checked), every stage substitutes the pre-computed **Peru sewage metagenomics study** dataset (6 samples, 3 collection sites: Lima, Cusco, Iquitos) that 1.x embeds directly in the script as `DEMO_TAXONOMY`/`DEMO_RESISTOME`/`DEMO_PATHWAYS` dicts, instead of invoking Kraken2/Bracken/RGI/HUMAnN3. This exactly matches 1.x's `--demo` flag output, just derived from input filenames instead of an argparse flag, so the DAG's `command_template` stays identical for demo and real runs.

Real runs need actual bioinformatics binaries and multi-gigabyte reference databases — see Dependencies.

## Dependencies

Python (bundled by `environment.yml`): `pandas`, `numpy`, `matplotlib`, `seaborn`, `scipy`, `biopython`. Sufficient on their own for demo mode.

Real-data mode additionally needs, **not bundled by this port** (install and provide paths via the `kraken2_db`/`humann_db` inputs):

| Tool | Database | Size | Notes |
|---|---|---|---|
| `kraken2` | Standard-8 or PlusPF | 8–70 GB | `--kraken2-db` input |
| `bracken` | (built from the Kraken2 DB) | included | Read-length specific, default 150 bp, hardcoded in `scripts/common.py` |
| `rgi` | CARD | ~500 MB | Auto-downloaded via `rgi auto_load`; no `_db` input needed |
| `humann` | ChocoPhlAn + UniRef90 | ~15 GB | `--humann-db` input, or pass `skip` |

Encoded methodological decisions (unchanged from 1.x, not user-tunable — see `scripts/common.py`): Kraken2 confidence threshold 0.2, Bracken species-level re-estimation with a 10-read minimum, RGI "Perfect"+"Strict" hits only (no "Loose"), WHO Bacterial Priority Pathogens List mapping, thread count auto-detected from available CPUs.

## Run

```bash
# Demo — no external tools or databases required
clawbio start skills/claw_metagenomics \
  --input r1=skills/claw_metagenomics/data/demo_R1.fastq.gz \
  --input r2=skills/claw_metagenomics/data/demo_R2.fastq.gz \
  --input kraken2_db=demo \
  --input humann_db=demo

clawbio next / open / done   # loop through taxonomy, resistome, functional, figures, report
clawbio bundle

# Real data (requires kraken2/bracken/rgi/humann on PATH + real databases)
clawbio start skills/claw_metagenomics \
  --input r1=/data/sample_R1.fastq.gz \
  --input r2=/data/sample_R2.fastq.gz \
  --input kraken2_db=/refs/kraken2_standard8 \
  --input humann_db=/refs/humann3
```

`taxonomy`, `resistome`, and `functional` are all pending as soon as the run starts (no shared prereqs) — run them sequentially or in any order; the CLI enforces the `figures`/`report` gates, not sibling order. `clawbio bundle` writes `commands.sh`/`checksums.sha256`/`environment.yml` for the whole run; the 1.x script's own internal reproducibility-bundle writer was dropped from this port for that reason (2.0's bundle is authoritative and derived from the event log, not duplicated per skill).

## Safety

> ClawBio is a research and educational tool. It is not a medical device and does not provide clinical diagnoses. Consult a healthcare professional before making any medical decisions. Antimicrobial resistance findings must be confirmed by culture-based susceptibility testing.

## Citations

- Wood, D.E., Lu, J. & Langmead, B. (2019). Improved metagenomic analysis with Kraken 2. *Genome Biology*, 20, 257.
- Lu, J. et al. (2017). Bracken: estimating species abundance in metagenomics data. *PeerJ Computer Science*, 3, e104.
- Alcock, B.P. et al. (2023). CARD 2023. *Nucleic Acids Research*, 51(D1), D419-D430.
- Beghini, F. et al. (2021). Integrating taxonomic, functional, and strain-level profiling with bioBakery 3. *eLife*, 10, e65088.
- Corpas, M. (2026). ClawBio. https://github.com/ClawBio/ClawBio
