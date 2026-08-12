# nfcore_sarek_wrapper

Validates a samplesheet, runs strict preflight, and composes the exact `nf-core/sarek` 3.8.1 Nextflow command for germline / tumor-only / somatic-paired variant calling and annotation — without executing Nextflow. Port of ClawBio 1.x [`nfcore-sarek-wrapper`](https://github.com/ClawBio/ClawBio/tree/main/skills/nfcore-sarek-wrapper).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
samplesheet_validate -> preflight -> build_params -> build_command -> report
```

5 steps, a genuine linear chain (like `phylogenetics_builder`, not a
fan-out/fan-in like `gwas_lookup`): each stage's output feeds the next,
mirroring the 1.x orchestrator's own real sequence
(`nfcore_sarek_wrapper.py`'s `_run_wrapper`: samplesheet prep -> preflight ->
[build params + compose command] -> execute -> report) with the "execute"
step removed and "report" narrowed to describe what was validated/prepared
rather than a completed run's outputs.

**What this DAG validates/prepares (real, sandbox-runnable Python):**
- `samplesheet_validate` — every samplesheet-shape rule from 1.x's
  `samplesheet_builder.py`: required columns per `--step`, FASTQ/Spring/BAM/
  CRAM/VCF mutual exclusivity, tumor/normal pairing inference, varlociraptor
  contamination requirements, path existence.
- `preflight` — every rule from 1.x's `preflight.py` (§5.1-§5.6: step/aligner/
  enum validation, iGenomes genome-key validation, tool×pairing compatibility,
  flag-combination rules, reference-path existence, annotation-cache
  requirements) *except* the Java/Nextflow/container-backend binary probes,
  which are skipped when `skip_runtime_checks=true` (the sandbox/CI path —
  see Gotchas below).
- `build_params` — the real `params_builder.py`: assembles the effective
  `params.yaml` Sarek would consume.
- `build_command` — the real `command_builder.py`: composes the exact
  `nextflow run nf-core/sarek -r 3.8.1 -profile ... -params-file ...` command
  a real run would execute, and writes it to
  `reproducibility/commands_preview.sh`.
- `report` — fans in all four prior stages into `report.md` / `result.json`,
  mirroring `gwas_lookup`'s `merge -> report` shape.

**What a real run additionally needs (not done by this DAG):**
Nextflow >=25.10.2, Java >=17, a container runtime (Docker/Singularity/
Apptainer/Podman/Conda/...), and — unless `--demo` — local reference genome
data. `reproducibility/commands_preview.sh` is composed but **never executed**
by this port. This is not a corner cut for the port: the 1.x wrapper's own
CLI already draws this exact line via its `--check` flag ("run preflight +
samplesheet validation only; no Nextflow") — this DAG models that path.

No conditionals: every 1.x CLI flag this port surfaces is a `required: true`
pipeline.yaml input with a documented sentinel default below — `pipeline.yaml`
has no per-run default-value mechanism and `command_template` must stay a
static string. The 1.x wrapper exposes 150+ Sarek passthrough flags (its own
SKILL.md documents the full analysis parameter surface); this port surfaces
the subset that preflight/params/command-building actually branch on and
covers everything else via the `extra_params_json` escape hatch — a JSON
object of native Sarek param overrides, the file-based equivalent of 1.x's
repeatable `--extra-param key=value`.

## Inputs

| Name | Sentinel default | Description |
|---|---|---|
| `input_samplesheet` | — | Path to a Sarek samplesheet (.csv/.tsv/.json/.yaml/.yml), or `none` when `demo=true` |
| `step` | `mapping` | Sarek `--step`: `mapping` / `markduplicates` / `prepare_recalibration` / `recalibrate` / `variant_calling` / `annotate` |
| `tools` | `none` | Comma-separated `--tools` (e.g. `haplotypecaller,strelka`), or `none` |
| `skip_tools` | `none` | Comma-separated `--skip_tools`, or `none` |
| `aligner` | `bwa-mem` | `bwa-mem` / `bwa-mem2` / `dragmap` / `sentieon-bwamem` / `parabricks` |
| `genome` | `none` | iGenomes key (e.g. `GATK.GRCh38`), or `none` for a custom `--fasta` reference |
| `igenomes_ignore` | `false` | `true` to disable iGenomes and require `--fasta` |
| `fasta` | `none` | Path to a custom reference FASTA, or `none` |
| `wes` | `false` | `true` for whole-exome/panel mode |
| `profile` | `docker` | Nextflow backend profile: `docker` / `singularity` / `apptainer` / `podman` / `conda` / `mamba` / ... |
| `demo` | `false` | `true` to compose the upstream `-profile test` dataset (see Demo mode) |
| `allow_remote_inputs` | `false` | `true` to permit `s3://`/`gs://`/`https://`/... samplesheet or reference paths (local-first by default) |
| `skip_runtime_checks` | `false` | `true` to skip the Java/Nextflow/container-backend preflight probes — **sandbox/CI only**, see Gotchas |
| `extra_params_json` | `none` | Path to a JSON object of additional native Sarek params, or `none` — escape hatch for the 150+ flags not individually exposed |
| `pipeline_version` | `3.8.1` | Pinned nf-core/sarek tag (this port's rules are validated against 3.8.1 only) |
| `pipeline_local` | `none` | Path to a local nf-core/sarek checkout, or `none` to use the remote pipeline |
| `sarek_output_dir` | `none` | The *future* real Nextflow `--output` directory (checked for the `OUTPUT_DIR_INSIDE_REPO` rule only — see Gotchas), or `none` |
| `arm` | `false` | `true` to compose the `arm64` profile (Apple Silicon / AWS Graviton) |
| `gpu` | `false` | `true` to compose the `gpu` profile |
| `spark_profile` | `false` | `true` to compose the `spark` profile |
| `mutect_profile` | `false` | `true` to compose the `mutect` TEST-DATA profile — **valid only under `demo=true`**; real runs must leave this `false` |

## Demo mode

Set `demo=true` and `input_samplesheet=none`. `samplesheet_validate` skips
validation (the upstream `-profile test` dataset ships its own samplesheet,
fetched by Nextflow itself over the network — not bundled here, matching
1.x's own "no local test data bundled" policy: see the 1.x `demo/README.md`).
`preflight`/`build_params`/`build_command` still run for real and correctly
compose a `test,docker`-profile command with every reference flag cleared
(mirrors 1.x's `_apply_demo_overrides`). Actually running the composed
command requires outbound network access (nf-core's test data lives on
GitHub) plus Nextflow/Docker — this port never does so.

## Example samplesheets (bundled fixtures)

`data/examples/samplesheet_germline.csv` (1 patient, 1 normal sample) and
`data/examples/samplesheet_somatic_paired.csv` (1 patient, tumor+normal pair)
under `data/examples/reads/` — tiny synthetic gzip placeholders (not real
sequencing data) sized only to exist and pass the FASTQ basename/existence
checks `samplesheet_validate` runs; they are not decodable FASTQ and are not
meant to be aligned. Use them to exercise the DAG's file-existence and
tumor/normal-pairing logic without a real dataset.

## Dependencies

Python (bundled by `environment.yml`): `pyyaml`. Sufficient on its own for
the full sandbox-runnable DAG (`skip_runtime_checks=true`).

Real-execution mode additionally needs, **not bundled by this port**:

| Requirement | Stage that needs it | Notes |
|---|---|---|
| Java >=17 | `preflight` (unless `skip_runtime_checks=true`) | `preflight._check_java()`, unmodified from 1.x |
| Nextflow >=25.10.2 | `preflight` (unless `skip_runtime_checks=true`); actual execution | Pinned min version per nf-core/sarek 3.8.1's `manifest.nextflowVersion` |
| A container runtime matching `profile` | `preflight` (unless `skip_runtime_checks=true`); actual execution | Docker/Singularity/Apptainer/Podman/Conda/Mamba/Shifter/Charliecloud |
| Reference genome data | actual execution only | An iGenomes key (network-resolved) or local `--fasta` + indices; not needed for `demo=true` |
| Outbound network access | `demo=true` execution only | Upstream `-profile test` fetches its dataset from GitHub |

Install Java + Nextflow for real preflight/execution:
```bash
conda install -c conda-forge openjdk=17
curl -s https://get.nextflow.io | bash   # or see nextflow.io/docs/latest/install.html
```

## Run

```bash
# Sandbox/CI path — fully runnable here, no external binaries required
clawbio start skills/nfcore_sarek_wrapper \
  --input input_samplesheet=skills/nfcore_sarek_wrapper/data/examples/samplesheet_germline.csv \
  --input step=mapping --input tools=haplotypecaller --input skip_tools=none \
  --input aligner=bwa-mem --input genome=GATK.GRCh38 --input igenomes_ignore=false \
  --input fasta=none --input wes=false --input profile=docker --input demo=false \
  --input allow_remote_inputs=false --input skip_runtime_checks=true \
  --input extra_params_json=none --input pipeline_version=3.8.1 \
  --input pipeline_local=none --input sarek_output_dir=none \
  --input arm=false --input gpu=false --input spark_profile=false --input mutect_profile=false

clawbio next / open / done   # loop through samplesheet_validate, preflight, build_params, build_command, report
clawbio bundle
```

Each `open` prints a `python3 .../scripts/*.py ...` command — run it (with a
`python3` that has PyYAML on its path; the repo's own `.venv` works if your
system `python3` doesn't) and `done` the emitted files. This port was
validated end-to-end this way, including `clawbio bundle`.

Real mode is the same invocation with `skip_runtime_checks=false` (and real
Java/Nextflow/Docker present) — `preflight` then runs 1.x's `run_preflight()`
completely unmodified.

## Gotchas (inherited from 1.x, plus one new to this port)

- **`skip_runtime_checks=true` is a sandbox/CI escape hatch, not a production
  setting.** It skips exactly `preflight.py`'s `_check_java()`,
  `_check_nextflow()`, and `_check_backends_for_profile()` — the three rules
  that require actually-installed binaries — while running every other 1.x
  preflight rule unmodified (see `scripts/preflight_check.py`'s
  `_run_preflight_reduced()`). Set it `false` for any run whose composed
  command you intend to execute; `preflight` will then correctly raise
  `MISSING_JAVA` / `MISSING_NEXTFLOW` / `MISSING_DOCKER` (etc.) if a required
  binary is absent — verified in this sandbox: with `skip_runtime_checks=false`
  and no functioning Java, `preflight` fails fast with `JAVA_VERSION_TOO_OLD`,
  exactly as designed.
- **`sarek_output_dir` maps 1.x's `OUTPUT_DIR_INSIDE_REPO` rule onto a DAG that
  never creates that directory.** 1.x's preflight also runs
  `OUTPUT_DIR_NOT_EMPTY` and a macOS+Docker `/tmp` warning against the
  Nextflow `--output` directory; this port checks only the repo-containment
  rule (against a documented placeholder when `sarek_output_dir=none`) since
  the emptiness check is meaningless before any run has happened.
- **`mutect_profile` is demo-only.** Composes `conf/test_mutect2.config`,
  which hardcodes Mutect2 `--normal-sample normal` — correct for the upstream
  test data, silently wrong (mislabels the normal sample) on any real paired
  run. `build_command` composes it unconditionally if you set it — this port
  does not re-implement 1.x's `_validate_wrapper_flags` guard that rejects
  `mutect_profile=true` outside `--demo`; enforce this yourself for now.
- **`--demo` clears all reference flags.** Passing `genome`/`fasta` alongside
  `demo=true` is accepted (no conditionals in pipeline.yaml to reject the
  combination) but `build_params`/`build_command` ignore them, exactly
  matching 1.x's `_apply_demo_overrides`.
- **Tool×mode pairing is inferred from the `status` column.** `haplotypecaller`
  needs a normal/germline sample; `ascat`/`msisensorpro`/`muse` need a
  tumor+normal pair under the same `patient`; `mutect2`/`sentieon_tnscope`/
  `controlfreec` auto-route between tumor-only and paired. See 1.x's SKILL.md
  for the full matrix — the rule logic (`preflight._check_tools_against_pairing`)
  is unchanged here.
- **`--split_fastq`/BQSR/SnpEff-cache/ASCAT-WES gotchas are all unchanged** —
  see the 1.x SKILL.md's Gotchas section; the rules that enforce them
  (`preflight._check_flag_compatibility`, `_check_reference_paths`,
  `_check_annotation_cache`) are byte-identical ports.

## Safety

- No patient data is bundled — `data/examples/` fixtures are synthetic
  placeholders, not real sequencing reads.
- Local-first by default: remote samplesheet/reference URIs are rejected
  unless `allow_remote_inputs=true` (unchanged from 1.x).
- This port never executes Nextflow, so it never launches a container runtime
  or downloads reference data on its own.

> ClawBio is a research and educational tool. It is not a medical device and does not provide clinical diagnoses. Consult a healthcare professional before making any medical decisions.

## Citations

- nf-core/sarek 3.8.1: https://github.com/nf-core/sarek
- GATK Best Practices: https://gatk.broadinstitute.org/hc/en-us/sections/360007226651-Best-Practices-Workflows
- VEP: https://www.ensembl.org/info/docs/tools/vep/index.html
