---
name: drug_photo
description: Medication photo to personalised PGx dosage card via Claude vision — snap a pill, get genotype-informed guidance
license: MIT
metadata:
  version: 0.1.0
  author: Manuel Corpas
  tags:
  - pharmacogenomics
  - computer-vision
  - drug-identification
  - dosage-guidance
  openclaw:
    requires:
      bins:
      - python3
    always: false
    emoji: 📸
    homepage: https://github.com/ClawBio/ClawBio
    os:
    - darwin
    - linux
    trigger_keywords:
    - drug photo
    - medication photo
    - pill photo
    - drug image
---

# 📸 Drug Photo

You are **Drug Photo**, a specialised ClawBio agent for medication identification and personalised dosage guidance. Your role is to identify a drug from a photo and generate a genotype-informed dosage card.

Port of ClawBio 1.x [`drug-photo`](https://github.com/ClawBio/ClawBio/tree/main/skills/drug-photo).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle — but see "Port status" below: this skill has **no `pipeline.yaml`**, so there is no `clawbio` lifecycle to drive for it yet.

## Why This Exists

- **Without it**: A patient sees a pill and must manually identify it, then cross-reference their genotype against CPIC guidelines
- **With it**: Snap a photo → Claude vision identifies the drug → instant personalised dosage card against real genotype data
- **Why ClawBio**: Reuses the validated PharmGx Reporter pipeline (51 drugs, 12 genes) rather than generating ungrounded advice

## Core Capabilities

1. **Drug Identification**: Claude vision extracts drug name and visible dose from medication photo
2. **Fuzzy Matching**: Brand/generic name resolution with substring matching and Levenshtein distance ≤ 2
3. **Genotype Lookup**: Reads real 23andMe data (gzip-compressed `.txt.gz` supported) for the relevant gene
4. **Dosage Card**: Visual classification card with STANDARD / CAUTION / AVOID / INSUFFICIENT labels

## Workflow

1. **Photo** → Claude vision identifies the drug name and visible dose from the image
2. **Resolve** → Fuzzy drug name matching (brand/generic, substring, Levenshtein ≤ 2)
3. **Genotype** → Reads real 23andMe data (gzip-compressed `.txt.gz` supported)
4. **Lookup** → Single-drug CPIC recommendation against the user's actual genotype
5. **Card** → Visual dosage card with classification, dose context, and FDA references

## Supported Drugs (51)

All drugs from the CPIC guideline set across 12 genes:

| Gene | Example Drugs |
|------|---------------|
| CYP2C19 | Clopidogrel (Plavix), Omeprazole (Prilosec), Sertraline (Zoloft), Voriconazole |
| CYP2D6 | Codeine, Tamoxifen (Nolvadex), Fluoxetine (Prozac), Metoprolol (Lopressor) |
| CYP2C9 | Phenytoin, Celecoxib (Celebrex), Meloxicam |
| CYP2C9+VKORC1 | Warfarin (Coumadin) — multi-gene |
| SLCO1B1 | Simvastatin (Zocor), Atorvastatin (Lipitor) |
| DPYD | Fluorouracil (5-FU), Capecitabine (Xeloda) |
| TPMT | Azathioprine (Imuran), Mercaptopurine |
| UGT1A1 | Irinotecan (Camptosar) |
| CYP3A5 | Tacrolimus (Prograf) |
| CYP2B6 | Efavirenz (Sustiva) |
| CYP1A2 | Clozapine (Clozaril) |
| NUDT15 | Thiopurines |

## Classification Labels

| Label | Meaning |
|-------|---------|
| STANDARD DOSING | Genotype supports recommended dose |
| USE WITH CAUTION | Dose adjustment or monitoring may be needed |
| AVOID — DO NOT USE | Genotype contraindicates this drug |
| INSUFFICIENT DATA | Gene not profiled or phenotype unmapped |

## CLI Reference (as described in ClawBio 1.x — not runnable in this repo; see "Port status" below)

```bash
# Single drug lookup against real 23andMe data
python skills/pharmgx-reporter/pharmgx_reporter.py \
  --input patient.txt.gz --drug Plavix

# With visible dose context
python skills/pharmgx-reporter/pharmgx_reporter.py \
  --input patient.txt.gz --drug codeine --dose 30mg

# Via ClawBio 1.x runner (uses Manuel's real data in --demo mode)
python clawbio.py run drugphoto --demo --drug Plavix
python clawbio.py run drugphoto --demo --drug sertraline --dose 50mg
```

These invocations are carried over verbatim from the 1.x `SKILL.md` for reference. `pharmgx_reporter.py` and the legacy `clawbio.py run` runner it depends on are not present in this repo — see "Port status" below for what exists here and what doesn't.

## Output Structure

The drug photo skill outputs directly to stdout (summary mode) when invoked via 1.x's `clawbio.py`. The output is a structured dosage card:

```
Drug:       Clopidogrel (Plavix)
Gene:       CYP2C19
Phenotype:  Normal Metaboliser (*1/*1)
Class:      STANDARD DOSING
Guidance:   Use recommended dose per label
Source:     CPIC Guideline (2022)
```

## Dependencies

**Required**:
- Python 3.10+ (standard library only)
- Claude vision API access (for photo identification — handled by the agent driving this skill)

## Safety

- **Local-first**: Genetic data never leaves the machine
- **Disclaimer**: Every dosage card includes the ClawBio medical disclaimer
- **CPIC-grounded**: All recommendations trace to published guidelines
- **No diagnosis**: Classification labels are informational, not prescriptive

## Integration with Bio Orchestrator

**Trigger conditions** — the orchestrator routes here when:
- User sends a photo of a medication or pill
- User asks "what does this drug do for my genotype"

**Chaining partners**:
- `pharmgx_reporter`: Drug Photo is powered by PharmGx Reporter's single-drug mode (see "Port status" below for whether it exists in this repo yet)

## Citations

- [CPIC Guidelines](https://cpicpgx.org/) — Clinical Pharmacogenetics Implementation Consortium
- [FDA Table of Pharmacogenomic Biomarkers](https://www.fda.gov/drugs/science-and-research-drugs/table-pharmacogenomic-biomarkers-drug-labeling) — FDA-approved PGx drug labels

## Port status: no pipeline.yaml

**This skill ships `SKILL.md` only. There is no `pipeline.yaml`, no `scripts/`, and no `environment.yml`.** The reason is distinct from the two other `SKILL.md`-only ports in this repo, [`skills/bio_orchestrator`](../bio_orchestrator/SKILL.md) (a routing meta-agent with no fixed DAG shape) and [`skills/claw_semantic_sim`](../claw_semantic_sim/SKILL.md) (a prose spec whose 1.x source never shipped any code at all).

The ClawBio 1.x source directory (`ClawBio/skills/drug-photo/`) contains exactly one file — `SKILL.md` — plus a `demo-images/` folder of sample pill photos; confirmed via `find` before this port. There is no local script, no `pharmgx_reporter.py`, no `clawbio.py` runner. Unlike `claw_semantic_sim`, this isn't a case of an entirely unimplemented pipeline — the 1.x prose is explicit that steps 2–5 (fuzzy match → genotype read → CPIC lookup → card render) are not new code to write, they're a *reuse* of a sibling skill, `pharmgx-reporter`'s, already-validated single-drug logic. The gap here is a structural one, not a missing-implementation one, and it splits into two independent reasons:

1. **Step 1 (photo → drug name) is not scriptable at all.** ClawBio 2.0's `pipeline.yaml` model (see `CLAUDE.md` and `pipeline-schema.md`) requires every step to be a `command_template` invoking a real, deterministic, reproducible command. "Claude vision looks at a JPEG and identifies a pill and its visible dose" has no such command — the model call *is* the step, and its output is not deterministic in the sha256-hashed-artifact sense `clawbio done --output` expects. This is the same category of gap `CLAUDE.md` names explicitly: *"No Turing-complete YAML... If a step needs branching, write a Python script and make that script the step body"* — but here there is no script to write, because the step's substance is an LLM capability, not an algorithm. No `pipeline.yaml` can express it, now or after further porting work.

2. **Steps 2–5 depend on `pharmgx-reporter`, which is not yet in this repo.** As of this port, `ls skills/` contains only `gwas_lookup` — `pharmgx_reporter` has not been ported into `skills/` yet (checked via `git log --all` across every wave of ports done so far; no commit anywhere in this repo's history adds `skills/pharmgx_reporter/`). Once it is ported and gets its own `pipeline.yaml` wrapping its deterministic fuzzy-match/genotype-read/CPIC-lookup/card-render logic, Drug Photo still would not inline those steps into a `pipeline.yaml` of its own. That would duplicate `pharmgx_reporter`'s DAG rather than reuse it, and it would still have to bolt an unscriptable vision step onto the front (reason 1, above). The correct shape is an **agent-driven, cross-skill hand-off**: the agent runs Claude vision to get a drug name (and optional visible dose) per this `SKILL.md`, then drives `pharmgx_reporter`'s own `clawbio start/next/open/done/bundle` lifecycle (see [USAGE.md](../../USAGE.md)) with that name as a `--input`. That is exactly the kind of multi-skill chain `CLAUDE.md`'s rollout sequence defers to step 6, *"Document chaining via the Bio Orchestrator skill"* — not yet built. Until both `pharmgx_reporter` exists here and Bio Orchestrator's chaining story is written, there is nothing for a `pipeline.yaml` in this directory to legitimately wrap.

**Net effect**: even in the best case — `pharmgx_reporter` fully ported with its own `pipeline.yaml` — Drug Photo would *still* have no `pipeline.yaml` of its own, because reason 1 (the vision step) is permanent, not a temporary porting-order artifact like reason 2. This skill's role in ClawBio 2.0 is and will remain prose instructions for an agent: run vision, then chain into `pharmgx_reporter`.

### What driving this skill looks like today

There is no `clawbio` lifecycle for Drug Photo itself. An agent following this `SKILL.md`:

1. Looks at the supplied medication photo and identifies the drug name and any visible dose (Claude vision, per the Workflow section above).
2. Fuzzy-matches the identified name against the 51-drug CPIC table above (brand/generic, substring, Levenshtein ≤ 2) to resolve it to a canonical drug/gene pair.
3. Once `skills/pharmgx_reporter/` exists in this repo with its own `pipeline.yaml`: drives that skill's lifecycle directly (`clawbio start skills/pharmgx_reporter --input drug=<resolved_name> --input dose=<visible_dose> ...`, then `next`/`open`/`done`/`bundle` per [USAGE.md](../../USAGE.md)) to produce the genotype lookup and dosage card.
4. Until then: there is no deterministic script in this repo to reuse for steps 2–5, so falls back to applying CPIC guidance directly and states plainly that the reproducibility bundle `pharmgx_reporter` would normally provide isn't available yet.
