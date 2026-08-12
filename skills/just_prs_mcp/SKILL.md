# just_prs_mcp

Evidence-aware polygenic risk scores (PRS) from a local VCF/WGS file, computed through the validated `just-prs` engine reached via a pinned local `just-prs-mcp` MCP server. Port of ClawBio 1.x [`just-prs-mcp`](https://github.com/ClawBio/ClawBio/tree/main/skills/just-prs-mcp).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle — not applicable to *this* skill's own execution (see below); it's the reference for `pipeline.yaml`-bearing skills this one might chain with.

## No pipeline.yaml — here's why

Every other skill under `skills/` describes a fixed input → DAG-of-steps →
output shape that `clawbio start/next/open/done/bundle` validates and drives.
This skill can't fit that shape, for a reason specific to it (not the routing
reason `bio_orchestrator` has, or the non-scriptable-first-step reason a
photo-intake skill would have): **real PRS computation here is not a single
deterministic command — it is a conversation with a long-lived local server
process.**

`just_prs_mcp_bridge.py`'s live path (`analyze_with_client` /
`_absolute_risks_for_rows`) makes a *sequence* of async MCP tool calls
(`search_traits` → `compute_prs_by_trait` → `percentile` →
`assess_quality` → `absolute_risk`, repeated per scored model) against a
`just-prs-mcp` server that `uvx just-prs-mcp@0.3.1 stdio` spawns as a child
process and keeps alive for the duration of the client's `async with` block.
`pipeline.yaml` v1's `command_template` is one shell snippet per step, run
once, to completion, with no notion of "start a background server, then make
several calls against it, then tear it down" (see
[optional-steps-proposal.md](../../optional-steps-proposal.md) for the one
sanctioned escape hatch in 2.0 today — optional/skippable steps — which
doesn't cover this either). Splitting the tool-call sequence into separate
`pipeline.yaml` steps wouldn't help: each step would still need its own live
server, and DAG steps can't share one long-running child process across
`clawbio open`/`clawbio done` invocations.

I investigated whether a genuine deterministic, fully local path exists that
could stand in as a `command_template` (per this port's brief: a stub/mock
server mode, or the `just-prs` engine being importable as a local library
without the MCP transport). It does not, in the shipped code:

- **`--demo` is not that path.** `run_demo()` loads a fixed,
  already-computed JSON fixture (`examples/demo_trait_report.json`) and maps
  it through the same report/CSV/JSON writers the live path uses. It never
  calls the MCP client, never touches whatever VCF you pass, and — critically
  — **ignores `--input` entirely**: the report always describes the same
  three canned PGS rows for the bundled `examples/demo_patient.vcf`,
  regardless of what file you actually supply. It's a genuine offline
  regression check for the *report-mapping and disclosure logic* (ancestry
  defaulting, build-mismatch withholding, model-agreement math, output
  contract) — the same purpose `example/variant_annotation`'s `cp`/`echo`
  placeholders serve for the CLI tutorial — not a way to score a real
  sample. Wiring it up as a `pipeline.yaml` step with `input_vcf` declared
  as a required input would be misleading: the DAG would accept a real VCF
  and silently never look at it.
- **No local `just-prs` library import exists.** The engine that actually
  computes `sum(effect_weight × dosage)`, percentiles, and absolute risk is
  a separate PyPI package (`just-prs-mcp`) launched via `uvx` at a pinned
  version; it is not vendored, not a declared dependency of this skill
  (`fastmcp`/`typer` are the only two — see Dependencies below), and not
  importable as a Python library from this repo.
- **The test suite's `FakeClient`** (in the 1.x
  `tests/test_just_prs_mcp.py`, not ported here — see "What wasn't ported")
  implements the same `ToolClient` protocol with canned responses, which is
  exactly a mock-server pattern — but it exists only as a test double, not
  as a shipped `--fake`/`--stub` CLI mode. Inventing a production stub mode
  the 1.x skill never shipped would be adding capability under the banner
  of "porting," which this project's own precedent
  (`skills/claw_ancestry_pca/SKILL.md`'s "what this skill actually computes")
  treats as a documentation failure, not a shortcut worth taking.

So: **no `pipeline.yaml`**, following the same pattern as
[`skills/bio_orchestrator/SKILL.md`](../bio_orchestrator/SKILL.md) (routing
meta-agent, no fixed DAG shape) — but for a different, execution-model
reason rather than a routing reason. `scripts/just_prs_mcp_bridge.py` and
`scripts/mcp_client.py` are still fully ported and usable directly, exactly
as ClawBio 1.x shipped them, for anyone who has (or can spin up) a real
`just-prs-mcp` server.

## Trigger

**Fire this skill when the user says any of:**
- "compute PRS from my VCF"
- "score this WGS genome for type 2 diabetes"
- "run an evidence-aware PRS report from this VCF"
- "use just-prs on my genome"
- "compare the PRS models for this trait"

**Do NOT fire when:**
- The input is a 23andMe or AncestryDNA text export — that's `gwas_prs` territory (unported as of this port; see `bio_orchestrator`'s routing table).
- The input is raw FASTQ/BAM requiring variant calling first.
- The user asks for one variant's disease association — that's `gwas_lookup` ([skills/gwas_lookup](../gwas_lookup/)).
- A bare VCF is supplied without PRS or absolute-risk intent.

## Scope

**One skill, one task.** Computes and reports PRS evidence from a local,
already-called VCF via a live `just-prs-mcp` server. Does not call variants,
infer ancestry, or diagnose disease.

## Input Formats

| Format | Extension | Required fields |
|---|---|---|
| VCF 4.x | `.vcf` | `#CHROM`, `POS`, `REF`, `ALT`, sample `GT` |
| Compressed VCF | `.vcf.gz`, `.vcf.bgz` | Same fields, bgzip-compatible |

A VCF fixture must declare the `GT` FORMAT header; real readers omit an
undeclared genotype field.

## Running it (outside the `clawbio` DAG)

```bash
# One-time: a Python environment with the two declared dependencies.
uv run --with 'typer>=0.27.0,<1' --with 'fastmcp>=3.4.4,<4' \
  python3 skills/just_prs_mcp/scripts/just_prs_mcp_bridge.py --demo \
  --output /tmp/just_prs_demo

# Live scoring (requires uvx on PATH; fetches and runs the pinned
# just-prs-mcp@0.3.1 package as a local stdio child process):
uv run --with 'typer>=0.27.0,<1' --with 'fastmcp>=3.4.4,<4' \
  python3 skills/just_prs_mcp/scripts/just_prs_mcp_bridge.py \
  --input sample.vcf.gz \
  --trait "type 2 diabetes" \
  --superpopulation EUR \
  --output output/just-prs-t2d

# Single PGS ID instead of a trait search:
... just_prs_mcp_bridge.py --input sample.vcf.gz --pgs-id PGS000014 --output output/just-prs-single
```

`--help` lists every flag (`--trait` / `--trait-id` / `--pgs-id` — exactly
one required; `--superpopulation`; `--profile curated|all`; `--top-n`;
`--limit`; `--timeout-seconds`).

## Demo

```bash
uv run --with 'typer>=0.27.0,<1' --with 'fastmcp>=3.4.4,<4' \
  python3 skills/just_prs_mcp/scripts/just_prs_mcp_bridge.py --demo --output /tmp/just_prs_demo
```

Deterministic and fully offline — no network call, no MCP server. Combines
`examples/demo_patient.vcf` (synthetic 3-variant GRCh38 VCF) with a
provenance-labelled, upstream-shaped cached response
(`examples/demo_trait_report.json`) to exercise the report/CSV/JSON/
reproducibility writers end to end. **It demonstrates report mapping, not
numerical validation** — see "No pipeline.yaml" above for why this can't
stand in as a `pipeline.yaml` step. Verified working during this port (see
commit message for the exact validation command and output).

## Algorithm / Methodology (live path)

1. Resolve a specific ontology trait or PGS Catalog score (`search_traits` → `resolve_trait`, or a direct `--pgs-id`).
2. Compute `sum(effect_weight × dosage)` in upstream `just-prs`, reached via `compute_prs`/`compute_prs_by_trait`.
3. Retain matched/total variant coverage and weight-mass coverage (`C_wt`) rather than collapsing to match rate alone.
4. Percentile the score against the selected 1000 Genomes superpopulation (`percentile` tool call) and retain its reliability verdict — absolute risk is only requested when `reliable is True`.
5. Curate trait panels using the upstream criteria-based `profile` and disclose every filtered/omitted/failed model count (`filter_summary`, `n_filtered`, `n_omitted`, `n_failed`).
6. Compare multiple reliable models descriptively (`_agreement`): reliable count, min/max/spread/mean — never an invented agreement threshold.

**Key parameters**: superpopulations AFR/AMR/EAS/EUR/SAS/AUTO (1000 Genomes); default profile `curated`; default returned models 5.

## Output Structure

```text
output_directory/
├── report.md
├── result.json
├── tables/
│   └── scores.csv
└── reproducibility/
    ├── commands.sh
    ├── checksums.sha256
    └── mcp.stderr.log        # live runs only
```

## Dependencies

**To run this script at all** (demo or live):
- Python ≥ 3.11 (per upstream frontmatter; independent of this repo's own `clawbio` CLI, which targets ≥ 3.9 — they are separate Python processes).
- `fastmcp>=3.4.4,<4` — MCP stdio client.
- `typer>=0.27.0,<1` — CLI.

**Additionally, for live (non-`--demo`) runs**:
- `uvx` on `PATH` — launches the isolated, version-pinned `just-prs-mcp@0.3.1` server as a local stdio child process.
- Network egress to the public PGS Catalog for trait/score metadata and scoring files (the offline demo makes no network calls).

No `environment.yml` is shipped — there is no `pipeline.yaml` for `clawbio bundle` to pin an environment against; the two dependencies above are declared here in prose, same as `skills/bio_orchestrator` (also `pipeline.yaml`-less) ships no environment file.

## Gotchas (carried over from ClawBio 1.x)

- **Match rate is not model coverage.** It counts variants equally; use `C_wt` (weight-mass coverage) as the scale-free honesty signal instead.
- **The highest percentile is not "the answer."** Models can disagree because of coverage, ancestry, and model design — report the reliable-model spread and filtering provenance, not the best-looking number.
- **A missing absolute-risk result is not average risk.** Missing prevalence or effect-size evidence means the estimate is unavailable, not that it's normal.
- **EUR being the default does not mean it's safe to omit.** Silent EUR-referenced percentiles are an equity failure mode — the bridge warns on stderr and in the report whenever `--superpopulation` is omitted (or `AUTO` resolves to EUR without upstream evidence for it).
- **An empty curated row list is not necessarily a failed run.** The engine may have scored models and then explicitly excluded every one for weak evidence or coverage — inspect `n_filtered` and `filter_summary`.
- Do not resolve trait-search ambiguity by guessing; `resolve_trait` raises `AmbiguousTraitError` and requires `--trait-id`.
- Do not interpret a build-mismatched score. Enforced, not advisory: on `build_mismatch`, absolute risk is withheld and the report opens with a warning banner.

## Safety

- **Local-first**: the VCF stays on the machine. The bridge passes only its resolved local path to the child process (never file bytes) and has no upload path of its own. Trust boundary: `uvx` fetches and runs the pinned third-party `just-prs-mcp` package — that process is what actually reads the genome. ClawBio performs no upload itself; egress is delegated to a version-pinned dependency, not eliminated.
- **Credential isolation**: `server_environment()` forwards only an allow-listed runtime/network/cache environment (`_CHILD_ENV_ALLOWLIST` in `scripts/just_prs_mcp_bridge.py`) to the child process; unrelated API keys and service credentials are never forwarded.
- **Network egress**: live runs fetch only public PGS Catalog metadata, scoring files, and reference distributions. The offline demo makes no network calls.
- **Consent boundary**: never switch this bridge to hosted HTTP/SSE for personal genomic data — a remote server cannot access the local VCF path and must not receive its bytes.
- **Disclaimer**: every report includes the standard ClawBio medical disclaimer.
- **Audit trail**: reports record versions, input checksum, replay command (`reproducibility/commands.sh`), and output checksums (`reproducibility/checksums.sha256`) — without copying genotype content into outputs.

## Agent Boundary

The agent dispatches, asks for ancestry/trait clarification, and explains. The script executes scoring and evidence retrieval. The agent must not override upstream reliability verdicts, invent an absolute risk, or suppress model failures.

## Integration with Bio Orchestrator

Routed from [`skills/bio_orchestrator/SKILL.md`](../bio_orchestrator/SKILL.md) under `just_prs_mcp` — a VCF/WGS input plus explicit PRS/polygenic-risk/absolute-risk intent (PRS routing there is intent-aware: a DTC 23andMe/AncestryDNA file routes to `gwas_prs` instead, and a risk-score mention alongside a competing intent like variant annotation or ACMG classification does not get hijacked into PRS routing). Because this skill has no `pipeline.yaml`, Bio Orchestrator's `orchestrator.py --input ...` would report `skill_kind: script` (or `unported`, since this repo's `bio_orchestrator` routing table predates this port) rather than `pipeline` — follow this `SKILL.md` directly rather than driving it through `clawbio`.

## What wasn't ported

- **`INTENTS.json`.** 1.x's `clawbio.cli.SKILLS` registry — the thing `INTENTS.json` describes routes/aliases for — doesn't exist in ClawBio 2.0; routing is `bio_orchestrator`'s job now (see its own SKILL.md's "No skill registry" note for the identical situation with a different port). A per-skill intents file with no registry to feed would be dead weight.
- **`tests/`.** The 1.x test suite (`test_just_prs_mcp.py`, `test_live_integration.py`) is not carried over — this port ships the runtime code and demo fixtures, not the upstream test harness (`tests/` at this repo's root is reserved for the `clawbio` CLI's own suite per `CLAUDE.md`, and per this port's brief should not be edited by individual skill ports). `test_just_prs_mcp.py` was read carefully during this port specifically to confirm `--demo` never touches the MCP client — see "No pipeline.yaml" above.
- **1.x's self-bundling helpers** (`clawbio.common.checksums`/`report`/`textio`/`reproducibility`). ClawBio 2.0 has no equivalent shared library — `scripts/just_prs_mcp_bridge.py` re-implements the same envelope/report/checksum shapes locally and dependency-free, the same pattern `skills/rnaseq_de/scripts/rnaseq_de.py` and `skills/bio_orchestrator/orchestrator.py` use for the identical 1.x dependency.

## Citations

- [PGS Catalog](https://www.pgscatalog.org/) — public score metadata and scoring files.
- [just-prs](https://github.com/dna-seq/just-prs) — scoring, normalization, percentile, quality, PLINK2-parity validation (upstream; not vendored here).
- [just-prs-mcp](https://github.com/dna-seq/just-prs-mcp) — typed MCP contracts, curated trait workflow, local stdio privacy boundary (upstream; launched via `uvx`, not vendored here).

*ClawBio is a research and educational tool. It is not a medical device and does not provide clinical diagnoses. Consult a healthcare professional before making any medical decisions.*
