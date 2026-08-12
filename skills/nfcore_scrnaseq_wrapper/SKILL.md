# nfcore_scrnaseq_wrapper

Validates and prepares a real `nf-core/scrnaseq` 4.1.0 run (upstream single-cell RNA-seq preprocessing from FASTQ, 10x-aware, producing `.h5ad`): resolves the pipeline source, normalizes and validates the samplesheet, runs preflight (Java/Nextflow/backend/reference/protocol checks), and composes the effective `params.yaml` and exact `nextflow run` command — without ever invoking Nextflow. Port of ClawBio 1.x [`nfcore-scrnaseq-wrapper`](https://github.com/ClawBio/ClawBio/tree/main/skills/nfcore-scrnaseq-wrapper).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## What this DAG does — and does not — do

This is the largest of ClawBio's three `nfcore-*-wrapper` ports, and the
sandbox this repo runs in has none of `nextflow`, `docker`/`singularity`, or
reference genome data. That is expected, not a bug: **this DAG validates and
prepares a real run; it never executes one.**

Concretely:

- `resolve_pipeline_source`, `validate_samplesheet`, `build_params`, and
  `build_command` are pure Python (stdlib + PyYAML) — no external binary, no
  network. They genuinely run to completion in any sandbox and were
  exercised end-to-end while porting this skill (see "What was actually
  validated" below).
- `preflight` genuinely probes for Java ≥17, Nextflow ≥25.04.0, and the
  selected container/conda backend on `PATH`, and genuinely validates
  reference/protocol/preset compatibility — using the ClawBio 1.x
  `preflight.py` logic unchanged. In a sandbox without Nextflow installed,
  the Nextflow check **genuinely fails**, and the step reports that
  honestly (`ok: false`, `error_code: MISSING_NEXTFLOW` or similar).
- **Deliberate departure from ClawBio 1.x**: the 1.x wrapper aborts the
  whole process the instant any preflight check fails, specifically so
  Nextflow is never invoked against a broken setup. This port's `preflight`
  step keeps every check byte-for-byte identical but never aborts the step
  itself — it always writes `preflight_report.json` and exits 0. That is
  what lets `build_params`/`build_command`/`report` still run and hand you
  the exact command a real run would need, even when Nextflow itself isn't
  installed here. `ok: false` still means exactly what it always meant:
  **do not run the composed command until every failing check is fixed.**
- Real Nextflow execution, output parsing (`.h5ad` detection), and the
  provenance/reproducibility bundle a *completed* run writes are **not**
  ported — they need a live Nextflow process against real container/HPC
  infrastructure and real reference data, which is out of scope for a DAG
  that must run deterministically in this sandbox. `report`'s
  `nextflow_executed: false` field says this plainly in every run's
  `result.json`.

A real run additionally needs, beyond what this DAG can check or install:
**Nextflow ≥25.04.0**, **Java ≥17**, a running **Docker**/**Singularity**
(or conda/mamba) backend, and a **reference transcriptome/genome** (an
iGenomes shortcut such as `GRCh38`, or local `--fasta`/`--gtf`, or a
prebuilt aligner index).

## Curated input surface

The 1.x CLI exposes ~60 flags (six presets × aligner-specific tuning ×
Cell Ranger multiplexing × MultiQC/reporting knobs). ClawBio 2.0's
`pipeline.yaml` has no per-run default mechanism and `command_template` must
stay a static string, so — exactly like `phylogenetics_builder` — every
value a step script might branch on must be a `required: true` input,
supplied at `clawbio start` using the sentinel `none` for "not set." Rather
than declare all ~60 as pipeline inputs, this port exposes the same **curated,
non-passthrough subset** the source SKILL.md itself describes as policy
("This wrapper... is not a free-form passthrough."): the core fields needed
to validate and compose a `standard`/`star`/`kallisto`/`cellranger` run
against a genome shortcut or local FASTA+GTF. Cell Ranger ARC/Multi
multiplexing, RNA velocity tuning, `-c/--config` passthrough, `--resume`,
and the original `--demo` (which fetches nf-core's test data over the
network) are intentionally not exposed as DAG inputs — the ported library
modules (`scripts/preflight.py`, `scripts/params_builder.py`, ...) still
contain that logic unchanged, so extending the curated surface later is a
`pipeline.yaml`/step-script change, not a re-port.

## DAG

```
resolve_pipeline_source ─┬─────────────────────┐
validate_samplesheet ────┼─ preflight           │
                          └─ build_params ─── build_command ─── report
```

6 steps. `preflight` and `build_params` are independent siblings — both
depend only on `validate_samplesheet` (`preflight` also on
`resolve_pipeline_source`) — the same fan-out shape `gwas_lookup` uses for
its API fetches, just two branches instead of eight. `build_command` fans
back in on `resolve_pipeline_source` + `build_params`; `report` fans in on
all five prior steps, mirroring `gwas_lookup`'s `merge -> report` and
`phylogenetics_builder`'s provenance fan-in.

| Step | Ported from (ClawBio 1.x) | Emits |
|---|---|---|
| `resolve_pipeline_source` | `pipeline_source.py` | `pipeline_source_json` |
| `validate_samplesheet` | `samplesheet_builder.py` | `normalized_samplesheet_csv`, `samplesheet_summary_json` |
| `preflight` | `preflight.py` (`run_preflight`) | `preflight_report_json` |
| `build_params` | `params_builder.py` | `params_yaml`, `params_json` |
| `build_command` | `command_builder.py` | `nextflow_command_txt`, `nextflow_command_json` |
| `report` | new (fan-in of the above) | `report_md`, `result_json` |

## Inputs

| Name | Description |
|---|---|
| `samplesheet` | Path to an nf-core/scrnaseq samplesheet CSV (`sample,fastq_1,fastq_2,...`), or `data/demo_samplesheet.csv` |
| `preset` | `standard` (simpleaf) / `star` / `kallisto` / `cellranger` / `cellrangerarc` / `cellrangermulti` |
| `protocol` | Chemistry token (e.g. `10XV3`) — required by `standard`/`star`/`kallisto`; sentinel `none` |
| `genome` | iGenomes shortcut (e.g. `GRCh38`) — sentinel `none` if using `fasta`+`gtf` instead |
| `fasta` | Local genome FASTA path — sentinel `none` if using `genome` instead |
| `gtf` | Local gene annotation GTF path — sentinel `none` if using `genome` instead |
| `profile` | Execution backend: `docker` / `conda` / `singularity` / `apptainer` / ... |
| `pipeline_version` | Pinned `4.1.0` (this port's validations are 4.1.0-specific) |
| `allow_remote_inputs` | `true`/`false` — local-first by default; `true` permits `s3://`/`gs://`/... samplesheet or reference paths |
| `expected_cells` | Global expected-cell-count override (single-sample only) — sentinel `none` |
| `skip_cellbender` | `true`/`false` — disable the CellBender ambient-RNA subworkflow |
| `output_dir` | Where a **real** Nextflow run would write results; `preflight` validates and creates this directory (outside the repo, matching 1.x's `OUTPUT_DIR_INSIDE_REPO` guard) |
| `work_dir` | Nextflow work directory override — sentinel `none` uses Nextflow's own default |

## Demo mode

`data/demo_samplesheet.csv` + `data/demo_fastqs/*.fastq.gz` are bundled,
zero-byte placeholder FASTQs (same spirit as `gwas_lookup`'s bundled demo
fixture — no real sequencing data). They exist only so `validate_samplesheet`
has real files to check for existence/naming; their content is never read
(neither by this DAG nor, since Nextflow never runs, by anything else).

```bash
clawbio start skills/nfcore_scrnaseq_wrapper \
  --input samplesheet=skills/nfcore_scrnaseq_wrapper/data/demo_samplesheet.csv \
  --input preset=standard --input protocol=10XV3 --input genome=GRCh38 \
  --input fasta=none --input gtf=none --input profile=docker \
  --input pipeline_version=4.1.0 --input allow_remote_inputs=false \
  --input expected_cells=none --input skip_cellbender=true \
  --input output_dir=/tmp/scrnaseq_real_output --input work_dir=none
```

## What was actually validated (and what couldn't be)

Ran the full `start -> next -> open -> done` loop through all 6 steps and
`bundle`, in this repo's sandbox (no Java runtime, no Nextflow, no
Docker/Singularity):

- **Genuinely passed**: `resolve_pipeline_source` (falls back to the pinned
  remote `nf-core/scrnaseq` tag — no local sibling checkout exists here),
  `validate_samplesheet` (parsed and normalized the demo CSV, resolved FASTQ
  paths, wrote the schema-ordered output), `build_params` (composed a
  correct `params.yaml`: `aligner: simpleaf`, `genome: GRCh38`,
  `protocol: 10XV3`, `skip_cellbender: true`, no spurious
  `igenomes_ignore`), `build_command` (composed
  `nextflow run nf-core/scrnaseq -r 4.1.0 -profile docker -params-file ...`),
  `report`, and `bundle` (wrote `commands.sh`/`checksums.sha256`/`environment.yml`).
- **Genuinely failed, as expected**: `preflight` reports `ok: false` at the
  Java/Nextflow check (`java` resolves on `PATH` but this sandbox has no JRE
  behind it) — captured as structured JSON, not a crash, and the DAG still
  completes through `report`/`bundle` as designed.
- **Not exercised, and can't be in this sandbox**: an actual `nextflow run`
  against the composed command — needs Nextflow, a container runtime, network
  access to pull `nf-core/scrnaseq` + containers, and reference data.
- **Also confirmed as a genuine hard-fail** (not a silently-swallowed error):
  running `validate_samplesheet` against a samplesheet with a missing FASTQ
  path exits non-zero with `MISSING_FASTQ`, exactly like ClawBio 1.x — this
  step's failures are real gates, unlike `preflight`'s deliberately
  soft-reported ones.

## Dependencies

Python ≥3.11, PyYAML — sufficient for every step in this DAG (see
`environment.yml`). Ported library modules under `scripts/`
(`preflight.py`, `samplesheet_builder.py`, `params_builder.py`,
`command_builder.py`, `pipeline_source.py`, `schemas.py`, `errors.py`,
`nfcore_4_1_0_contract.py`) are copied near-verbatim from ClawBio 1.x; the
only changes are import-path fixes (no `clawbio.common.*` shared library
exists in ClawBio 2.0, so `textio.write_text_lf` is reimplemented locally in
`scripts/textio.py`) and dropping the 1.x same-process module-collision
guard (`_isolated_imports.py`), which is unnecessary here since every step
runs as its own `python3` subprocess.

**External requirements for a real run** (not installed by this port, not
present in this sandbox):

| Requirement | Used for |
|---|---|
| Nextflow ≥25.04.0 | Executing the composed command |
| Java ≥17 | Nextflow's own runtime requirement |
| Docker (running) / Singularity / Apptainer / conda / mamba | The selected `--profile` execution backend |
| Reference genome/transcriptome | iGenomes shortcut (`--genome`), or local `--fasta`+`--gtf`, or a prebuilt aligner index |

## Run

```bash
clawbio start skills/nfcore_scrnaseq_wrapper \
  --input samplesheet=<path/to/samplesheet.csv> \
  --input preset=standard --input protocol=10XV3 --input genome=GRCh38 \
  --input fasta=none --input gtf=none --input profile=docker \
  --input pipeline_version=4.1.0 --input allow_remote_inputs=false \
  --input expected_cells=none --input skip_cellbender=false \
  --input output_dir=/path/outside/repo/scrnaseq_run --input work_dir=none

clawbio next / open / done   # loop through resolve_pipeline_source,
                              # validate_samplesheet, preflight, build_params,
                              # build_command, report
clawbio bundle

# Read the result: .clawbio-run/out/report.md and result.json state
# `ready_to_run` (== preflight.ok) and print the exact nextflow command.
# If ready_to_run is true, run that command yourself outside of clawbio —
# this DAG never invokes Nextflow.
```

## Gotchas (inherited from ClawBio 1.x — see upstream SKILL.md for full detail)

- `standard`/`star`/`kallisto` require an explicit `protocol`; `auto` is
  CellRanger-only and is rejected for these three presets in preflight.
- `genome` and any of `fasta`/`gtf`/prebuilt index flags are mutually
  exclusive (`CONFLICTING_REFERENCES`) — auxiliary files (barcode
  whitelist, CMO/probe/feature sets) are not genome references and are
  compatible with `genome`.
- `output_dir` must be **outside** the ClawBio source tree —
  `preflight` rejects it with `OUTPUT_DIR_INSIDE_REPO` otherwise (parity
  with `nfcore-rnaseq-wrapper`/`nfcore-sarek-wrapper`).
- `preflight` **creates** `output_dir` on disk as part of validating it
  (matching ClawBio 1.x's `check_output_dir_available`), even though no
  pipeline output is ever written there by this DAG.

## Safety

> ClawBio is a research and educational tool. It is not a medical device and does not provide clinical diagnoses. Consult a healthcare professional before making any medical decisions.

Local-first by default: samplesheet FASTQs and reference paths are rejected
if they are remote URIs (`s3://`, `gs://`, `https://`, `ftp://`, ...) unless
`allow_remote_inputs=true`, matching ClawBio 1.x's policy.

## Citations

- [nf-core/scrnaseq 4.1.0](https://nf-co.re/scrnaseq/4.1.0)
- [nf-core/scrnaseq usage](https://nf-co.re/scrnaseq/4.1.0/docs/usage/)
- [nf-core/scrnaseq parameters](https://nf-co.re/scrnaseq/4.1.0/parameters/)
- [nf-core/scrnaseq output](https://nf-co.re/scrnaseq/4.1.0/docs/output/)
- [Nextflow](https://www.nextflow.io/)
