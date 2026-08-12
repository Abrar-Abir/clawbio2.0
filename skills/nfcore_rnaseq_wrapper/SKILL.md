# nfcore_rnaseq_wrapper

Strict-preflight wrapper for upstream bulk RNA-seq preprocessing via `nf-core/rnaseq` (STAR/Salmon, STAR/RSEM, HISAT2, or Bowtie2/Salmon), preparing FASTQ-to-count-matrix runs for downstream ClawBio DE skills. Port of ClawBio 1.x [`nfcore-rnaseq-wrapper`](https://github.com/ClawBio/ClawBio/tree/main/skills/nfcore-rnaseq-wrapper).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
resolve_source ------\
                       +--> preflight --> build_params --> build_command --\
prepare_samplesheet -/                                                     +--> report
      \_______________________________________________________________ ___/
```

6 steps. `resolve_source` and `prepare_samplesheet` have no prereqs and run
independently (a real fan-out, not a linear chain): the first decides whether
`nf-core/rnaseq` comes from a pinned sibling checkout or the remote pipeline,
the second validates/normalizes the samplesheet (or writes the `--demo`
stub). `preflight` fans in both. `build_params` and `build_command` chain off
`preflight`. `report` fans in every stage's file output, mirroring
`gwas_lookup`'s `merge -> report` shape over a mixed fan-out/chain instead of
pure fan-out.

**What this DAG validates and prepares (all sandbox-runnable, no external
infra):** samplesheet cross-checks (columns, strandedness, FASTQ/BAM basename
and path rules, duplicate/collision detection), reference-combination rules
(`--genome` xor `--fasta`+`--gtf`/`--gff`, additive overrides, prebuilt
indices), enum validation (aligner/pseudo-aligner/trimmer/ribo-tool/UMI-tool/
RSeQC modules/etc.), threshold bounds, contaminant/ribo path existence,
`--nextflow-config` params-override auditing, resume-manifest compatibility,
GENCODE autodetection, `reproducibility/params.yaml` composition, and the
exact `nextflow run ...` invocation a real run would launch.

**What it deliberately does NOT do:** run Nextflow. `build_command` writes
the composed command to a file; nothing in this DAG executes it. It also does
not check for Java/Nextflow/a container runtime being installed (1.x's
`preflight.py` genuinely hard-requires these even under `--check` — see
Gotchas) — a real run additionally needs Nextflow, Java, a container/env
backend, and (for non-demo runs) reference genome data. See Dependencies.

## Inputs

Every 1.x CLI flag this port exposes is a `required: true` pipeline.yaml
input with a documented sentinel default — pipeline.yaml has no per-run
default-value mechanism and `command_template` must stay a static string, so
every value a stage script might branch on has to be supplied explicitly at
`clawbio start` (same pattern as `phylogenetics_builder`).

| Name | Required | Description |
|---|---|---|
| `output` | yes | Target wrapper output directory (must be outside this repo — checked at `preflight`) |
| `demo` | yes | `true` to run the demo path (writes the upstream `-profile test` stub instead of requiring `input`) — sentinel default `false` |
| `input` | yes | Samplesheet CSV path, or `none` — required unless `demo=true` |
| `aligner` | yes | `star_salmon` / `star_rsem` / `hisat2` / `bowtie2_salmon` — sentinel default `star_salmon` |
| `genome` | yes | iGenomes name (e.g. `GRCh38`), or `none` |
| `fasta` | yes | Explicit reference FASTA path, or `none` |
| `gtf` | yes | Explicit reference GTF path, or `none` |
| `gff` | yes | Explicit reference GFF path, or `none` (dropped with a warning if `gtf` is also set) |
| `profile` | yes | Nextflow execution backend / composable profile string — sentinel default `docker` |
| `prokaryotic` | yes | `true` to compose the `prokaryotic` profile modifier — sentinel default `false` |
| `allow_remote_inputs` | yes | `true` to permit `s3://`/`https://`/... samplesheet or reference paths — sentinel default `false` |
| `skip_alignment` | yes | `true` for BAM-reprocessing or pseudo-alignment-only samplesheets — sentinel default `false` |
| `pipeline_version` | yes | Pinned `nf-core/rnaseq` tag — sentinel default `3.26.0` |
| `pipeline_local` | yes | Local pipeline checkout path, or `none` to use the pinned remote/sibling-checkout resolution |
| `allow_pipeline_version_override` | yes | `true` to permit a non-`3.26.0` pipeline version — sentinel default `false` |
| `work_dir` | yes | Nextflow work directory (local path or object-store URI), or `none` for the default `<output>/upstream/work` |

Not exposed as pipeline.yaml inputs (1.x has ~100 CLI flags; this port
exposes the audited reference/aligner/profile surface used in SKILL.md's own
CLI Reference examples plus everything `--check`/`--demo` exercise). Every
other 1.x flag — UMI options, contaminant screening, trimmer choice,
RSeQC modules, save/skip flags, resource tuning, `rnaseq-de` handoff, etc. —
is reachable by editing `scripts/args_common.py`'s `build_args()` call sites;
the underlying ported `preflight.py`/`params_builder.py` already handle them
via `getattr(args, field, default)` duck typing (see Gotchas).

## Demo mode

```
output=/tmp/clawbio_nfcore_demo demo=true input=none aligner=star_salmon
genome=none fasta=none gtf=none gff=none profile=docker
```

`prepare_samplesheet` writes the fixed `samplesheet.demo.csv` stub (matching
1.x exactly — no bundled FASTQs; `--demo` downloads nf-core's public
`-profile test` fixtures over the network only when Nextflow actually runs,
which this DAG never does). `build_params` composes `outdir`, `aligner`, and
`igenomes_ignore: true` — verified byte-for-byte identical to what 1.x's
`build_effective_params` produces for `--demo`. `build_command` composes
`nextflow run nf-core/rnaseq -r 3.26.0 -profile test,docker -params-file ...
-work-dir ...` — also verified against 1.x's `compose_profile`/
`build_nextflow_command`.

Real-data mode (`demo=false`) was also verified end-to-end against a
fabricated 1-sample paired-end FASTQ samplesheet with `genome=GRCh38`:
`prepare_samplesheet` resolved the relative FASTQ paths to absolute POSIX
paths and rejected nothing; `preflight` passed (1 warning: `/tmp` +
Docker-on-macOS/Colima incompatibility, a real warning the ported code
produces); `build_params` wrote `input: reproducibility/samplesheet.valid.csv`
(the schema-safe relative path) plus `genome: GRCh38`. A reference-omitted
run (no `genome`/`fasta`/`gtf`/`gff`) was also verified to fail cleanly at
`preflight` with the real `MISSING_REFERENCE` `SkillError` and its `fix`
message — the ported validation logic, not a stub.

## Dependencies

This DAG (all 6 steps) needs only:
- Python ≥ 3.10
- `pyyaml` ≥ 6.0 (params.yaml serialization)

A real Nextflow run — the command `build_command` writes but never
executes — additionally needs, **not covered by this DAG or its
`environment.yml`**:

| Requirement | Why |
|---|---|
| Nextflow ≥ 25.04.3 | Executes the pipeline `build_command` composes |
| Java ≥ 17 | Nextflow's runtime |
| Docker / Singularity / Apptainer / Podman / Conda-Mamba / Shifter / Charliecloud | Whichever backend `profile` names |
| Reference genome data | An iGenomes `genome` name (Nextflow fetches it) or your own `fasta`+`gtf`/`gff`; `demo=true` needs neither |

## Run

```bash
# Demo — no external binaries required, validates + prepares only
clawbio start skills/nfcore_rnaseq_wrapper \
  --input output=/tmp/clawbio_nfcore_demo --input demo=true --input input=none \
  --input aligner=star_salmon --input genome=none --input fasta=none \
  --input gtf=none --input gff=none --input profile=docker \
  --input prokaryotic=false --input allow_remote_inputs=false \
  --input skip_alignment=false --input pipeline_version=3.26.0 \
  --input pipeline_local=none --input allow_pipeline_version_override=false \
  --input work_dir=none

clawbio next / open / done   # loop through resolve_source, prepare_samplesheet,
                              # preflight, build_params, build_command, report
clawbio bundle

# Real data (still only validates + prepares -- see nextflow_command.txt to launch it yourself)
clawbio start skills/nfcore_rnaseq_wrapper \
  --input output=/path/outside/repo --input demo=false \
  --input input=/data/samplesheet.csv --input aligner=star_salmon \
  --input genome=GRCh38 --input fasta=none --input gtf=none --input gff=none \
  --input profile=docker --input prokaryotic=false \
  --input allow_remote_inputs=false --input skip_alignment=false \
  --input pipeline_version=3.26.0 --input pipeline_local=none \
  --input allow_pipeline_version_override=false --input work_dir=none
```

`resolve_source` and `prepare_samplesheet` are both immediately ready after
`start` (no shared prereq) — `clawbio next` returns whichever appears first
in YAML order; the CLI enforces prereqs, not sibling completion order. After
`build_command`, `<out>/nextflow_command.txt` holds the exact, unexecuted
`nextflow run ...` invocation; installing the Dependencies above and running
it yourself is the documented, external, out-of-DAG step that actually
launches the pipeline.

## Gotchas (inherited from 1.x — see source SKILL.md for full detail)

- **`preflight` here is deliberately narrower than 1.x's `run_preflight`.**
  1.x's `preflight.py` hard-requires Java/Nextflow presence and the chosen
  backend's daemon readiness (`_check_java`, `_check_nextflow[_presence]`,
  `_check_profile`) even under `--check` — this sandbox has none of them, so
  this DAG's `preflight` step calls every other real `_check_*` function
  `run_preflight` calls, in the same order, and records the omission via
  `runtime_checked_here: false` + `runtime_check_note` in
  `preflight_result.json` rather than silently skipping it or fabricating a
  pass. Compare `phylogenetics_builder`'s `align`/`build_tree`, which fall
  back to bundled demo data instead of hard-failing — nf-core/rnaseq's
  preflight has no such graceful-degradation path in 1.x, so this port does
  not invent one; it documents the split instead.
- **`--prokaryotic` does not auto-coerce `aligner` in this port.** 1.x
  distinguishes "user never passed `--aligner`" from "user explicitly passed
  `--aligner star_salmon`" to safely default prokaryotic runs to
  `bowtie2_salmon`. Because every pipeline.yaml input here is
  `required: true` (no per-run defaults), that distinction cannot be
  reconstructed — pass `aligner=bowtie2_salmon` explicitly for prokaryotic
  runs (mirrors nf-core/rnaseq's `conf/prokaryotic.config`; see source
  SKILL.md's Aligners table).
- **Per-step directories vs. one shared `--output` tree.** Unlike 1.x's
  single in-process run, this DAG's steps all receive the *same* `output`
  input and write the real wrapper's directory layout there
  (`<output>/reproducibility/samplesheet.*.csv`, `params.yaml`, `report.md`,
  `result.json`) — only the small JSON sidecars each step hands to the next
  (`pipeline_source.json`, `samplesheet_summary.json`,
  `preflight_result.json`, `params.json`, `nextflow_command.{txt,json}`) live
  under clawbio's own `.clawbio-run/out/`. This keeps the schema-safe
  relative `input:` path in `params.yaml` working exactly as 1.x computes it
  (`_schema_safe_input_path`), rather than falling back to an absolute path.
- Only `genome`/`fasta`/`gtf`/`gff` are exposed as reference inputs; 1.x's
  fuller set (`igenomes_base`, `transcript_fasta`, `additional_fasta`,
  `gene_bed`, `splicesites`, and the six `--*-index` flags) is not wired into
  `pipeline.yaml` but the ported `preflight.py`/`params_builder.py` already
  support them via `getattr` — add them to `args_common.build_args()` and the
  relevant step scripts' `argparse` calls if you need them.
- `--nfcore-native` (snake_case) flag-spelling equivalence from 1.x's
  launcher (`nfcore_rnaseq_wrapper.py`'s `_RnaseqArgumentParser`) is not
  ported — this DAG's step scripts use plain `argparse` with the hyphenated
  spellings only.
- See the source `SKILL.md`'s extensive Gotchas section (strandedness,
  FASTQ/BAM basename rules, `--genome` additive-override semantics, GENCODE
  autodetection window, macOS Docker memory/timeout tuning, resume-manifest
  drift fields, BAM-reprocessing aligner-parity requirement, etc.) — all of
  that validation logic is ported unmodified in `scripts/preflight.py` and
  exercised by the `preflight` step; only the flags this port exposes as
  pipeline.yaml inputs can trigger it from the CLI.

## Safety

> ClawBio is a research and educational tool. It is not a medical device and does not provide clinical diagnoses. Consult a healthcare professional before making any medical decisions.

## Citations

- [nf-core/rnaseq 3.26.0](https://nf-co.re/rnaseq/3.26.0)
- [nf-core/rnaseq usage](https://nf-co.re/rnaseq/3.26.0/docs/usage/)
- [nf-core/rnaseq parameters](https://nf-co.re/rnaseq/3.26.0/parameters/)
- [Nextflow](https://www.nextflow.io/)
