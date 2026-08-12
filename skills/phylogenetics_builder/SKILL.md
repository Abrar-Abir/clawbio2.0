# phylogenetics_builder

End-to-end maximum-likelihood phylogenetic tree inference: MSA (mafft/muscle/clustalw/kalign/tcoffee/prank), trimAl trimming, IQ-TREE2 ModelFinder model selection, and IQ-TREE2/RAxML-NG tree building with bootstrap support and optional rooting. Port of ClawBio 1.x [`phylogenetics-builder`](https://github.com/ClawBio/ClawBio/tree/main/skills/phylogenetics-builder).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
align -> trim -> select_model -> build_tree -> root -> render -> report
```

7 steps, a genuine linear chain (not a fan-out/fan-in like `gwas_lookup` or
`claw_metagenomics`) — the 1.x script threads one FASTA file through six
sequential in-process stages, each stage's output feeding the next
(alignment -> trimmed alignment -> model string -> Newick tree -> rooted
Newick -> parsed table + figure). Each `clawbio` step is one of those
stages, with the handoff as a file under `{out}` instead of a Python local
variable. `align`, `trim`, `select_model`, `build_tree`, and `root` each
also write a `*_meta.json` sidecar recording their provenance (which tool
ran, or why it fell back/was skipped) since none of them fail the run on a
missing binary — they degrade gracefully, exactly like 1.x. `report` fans
in all five sidecars plus `render`'s table/figure/tree, mirroring
`gwas_lookup`'s `merge -> report` shape.

Every 1.x CLI flag (`--aligned`, `--aligner`, `--no-trim`, `--model`,
`--engine`, `--bootstrap`, `--outgroup`, `--root`, `--threads`, `--seed`)
is a `required: true` pipeline.yaml input — there is no per-run default
value mechanism and `command_template` must stay a static string (no
conditionals), so every value a stage script might branch on has to be
supplied explicitly at `clawbio start`, using the sentinel values below
for "not set."

## Inputs

| Name | Required | Description |
|---|---|---|
| `input_file` | yes | Input FASTA (unaligned or pre-aligned), or `data/demo_alignment.fasta` for demo mode |
| `aligned` | yes | `true` if `input_file` is already an alignment (skips MSA) — sentinel default `false` |
| `aligner` | yes | `mafft` / `muscle` / `clustalw` / `kalign` / `tcoffee` / `prank` — sentinel default `mafft` (ignored if `aligned=true`) |
| `trim` | yes | `false` to skip trimAl (1.x's `--no-trim`) — sentinel default `true` |
| `model` | yes | Substitution model (e.g. `GTR+F+G4`), or `auto` to run ModelFinder — sentinel default `auto` |
| `engine` | yes | `iqtree2` / `raxml-ng` — sentinel default `iqtree2` |
| `bootstrap` | yes | `ufboot` / `standard` / `all` — sentinel default `ufboot` |
| `outgroup` | yes | Comma-separated outgroup taxa, or `none` — sentinel default `none` |
| `root` | yes | `midpoint` or `none` — sentinel default `none` |
| `threads` | yes | CPU thread count — sentinel default `2` |
| `seed` | yes | Random seed — sentinel default `42` |
| `demo` | yes | `true` to fall back gracefully (pass-through / pre-computed tree) instead of erroring when a binary is missing — sentinel default `false` |

## Demo mode

Pass `input_file=data/demo_alignment.fasta` (bundled: synthetic 12-taxon
primate alignment, 500 bp, pre-aligned) with `aligned=true` and `demo=true`.
`align` validates and passes the pre-aligned demo FASTA straight through
(no aligner invoked, matching 1.x's `--demo` behaviour, which always treats
its bundled data as pre-aligned). `select_model` and `trim` already degrade
gracefully by design (see Gotchas), so they need no demo awareness.
`build_tree` is the one stage that needs `demo=true`: without a live
`iqtree2`/`iqtree`/`raxml-ng` binary it falls back to the bundled
pre-computed tree at `data/demo_tree.nwk` (identical to 1.x's
`get_demo_fallback()`) instead of exiting non-zero. This exactly matches
1.x's "MANDATORY... never refuse" demo contract, just decided from the
`demo`/`aligned` input values instead of a separate `--demo` flag, so the
DAG's `command_template`s stay identical for demo and real runs.

Real runs need the external binaries in Dependencies below — without
`demo=true`, a missing binary is a hard error at `align` or `build_tree`
(trim and select_model never hard-fail either way, matching 1.x).

## Dependencies

Python (bundled by `environment.yml`): `biopython>=1.80`, `matplotlib>=3.5`,
`pandas>=2.0`. Sufficient on their own for demo mode.

Real-data mode additionally needs, **not bundled by this port**:

| Tool | Stage | Notes |
|---|---|---|
| `mafft` (default) / `muscle` / `clustalw` / `kalign` / `t_coffee` / `prank` | `align` | Install only the aligner(s) you use — `align.py` checks the one named by `--aligner` |
| `trimal` | `trim` | Optional — `trim` passes the alignment through untouched if absent |
| `iqtree2` (or `iqtree`) | `select_model`, `build_tree` (`engine=iqtree2`) | ModelFinder + default tree engine |
| `raxml-ng` | `build_tree` (`engine=raxml-ng`) | Alternative tree engine |
| `ete3` | `root` (`root=midpoint`) | Optional — falls back to Bio.Phylo's `root_at_midpoint`, then identity, if absent |

Install everything:
```bash
conda install -c bioconda iqtree raxml-ng mafft muscle trimal clustalw kalign3 t_coffee prank
pip install ete3
```

## Run

```bash
# Demo -- no external binaries required
clawbio start skills/phylogenetics_builder \
  --input input_file=skills/phylogenetics_builder/data/demo_alignment.fasta \
  --input aligned=true --input aligner=mafft --input trim=true \
  --input model=auto --input engine=iqtree2 --input bootstrap=ufboot \
  --input outgroup=none --input root=none \
  --input threads=2 --input seed=42 --input demo=true

clawbio next / open / done   # loop through align, trim, select_model, build_tree, root, render, report
clawbio bundle

# Real data (requires mafft/trimal/iqtree2 on PATH)
clawbio start skills/phylogenetics_builder \
  --input input_file=/data/sequences.fasta \
  --input aligned=false --input aligner=mafft --input trim=true \
  --input model=auto --input engine=iqtree2 --input bootstrap=ufboot \
  --input outgroup=none --input root=none \
  --input threads=4 --input seed=42 --input demo=false
```

Each step's `prereqs` gate strictly on the previous one — this is a linear
chain, not parallel siblings, so `clawbio next` returns exactly one ready
step at a time until `report`.

## Gotchas (inherited from 1.x — see source SKILL.md for full detail)

- ModelFinder appends `+F` to models; RAxML-NG rejects it. `build_tree.py`'s
  `adapt_model_for_engine()` strips it automatically when `engine=raxml-ng`.
- UFBoot support threshold is ≥ 95, not the standard-bootstrap ≥ 70.
- `--bootstrap all` node labels encode `alrt/abayes/ufb` with `/` delimiters;
  `newick_to_table()` takes the last `/`-separated field as the reported
  support value.
- `prank` writes to `{prefix}.best.fas`, not the requested output path —
  `align.py`'s `run_msa()` renames it automatically.

## Safety

> ClawBio is a research and educational tool. It is not a medical device and does not provide clinical diagnoses. Consult a healthcare professional before making any medical decisions.

## Citations

- Minh, B.Q. et al. (2020). IQ-TREE 2. *Molecular Biology and Evolution*, 37(5), 1530-1534.
- Kozlov, A.M. et al. (2019). RAxML-NG. *Bioinformatics*, 35(21), 4453-4455.
- Capella-Gutiérrez, S. et al. (2009). trimAl. *Bioinformatics*, 25(15), 1972-1973.
- Katoh, K. & Standley, D.M. (2013). MAFFT version 7. *Molecular Biology and Evolution*, 30(4), 772-780.
- Huerta-Cepas, J. et al. (2016). ETE3. *Molecular Biology and Evolution*, 33(6), 1635-1638.
- Talevich, E. et al. (2012). Bio.Phylo. *BMC Bioinformatics*, 13, 209.
