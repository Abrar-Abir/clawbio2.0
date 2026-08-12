# pharmgx_reporter

Pharmacogenomic report from DTC genetic data (23andMe/AncestryDNA): star-allele calling and CPIC drug guidance across 13 genes, 32 SNPs, and 59 medications. Port of ClawBio 1.x [`pharmgx-reporter`](https://github.com/ClawBio/ClawBio/tree/main/skills/pharmgx-reporter).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

> The 1.x `SKILL.md` frontmatter advertises "12 genes, 31 SNPs, 51 drugs" — that text predates an MTHFR/methotrexate addition to `pharmgx_reporter.py` that the frontmatter was never updated for. This port counts from the actual source (`PGX_SNPS`/`GENE_DEFS`/`GUIDELINES` dicts): 13 genes, 32 SNPs, 59 drugs.

## DAG

```
parse_and_profile -> lookup_drugs -> enrich_clinpgx -> report
```

Four steps, linear (no fan-out): 1.x's `main()` ran parse -> extract -> call
-> lookup -> enrich -> render as sequential in-process stages over one
already-parsed file, so — unlike `gwas_lookup`'s 8-way API fan-out — there
is nothing here to parallelize; each stage strictly needs the previous
stage's output.

`enrich_clinpgx` is declared as a normal step, not skippable. See
"Dependencies" below for why, and how it stays safe to run offline anyway.

## Inputs

| Name | Required | Description |
|---|---|---|
| `patient_file` | yes | Path to 23andMe or AncestryDNA raw genotype export (`.txt`/`.txt.gz`) |

## Outputs (emits)

| Emit | Path under `{out}` | Description |
|---|---|---|
| `profile_json` | `profile.json` | Format/build detection, PGx SNP panel found, per-gene diplotype + phenotype |
| `drug_recommendations_json` | `drug_recommendations.json` | CPIC classification (standard/caution/avoid/indeterminate) for all 59 drugs |
| `clinpgx_enrichment_json` | `clinpgx_enrichment.json` | Per-drug evidence level / CPIC-verified flag / guideline sources from the live ClinPGx API (possibly empty — see below) |
| `report_md` | `report.md` | Full markdown report: data quality warnings, panel limitations, gene profiles, detected variants, complete drug table, ClinPGx evidence, disclaimer, methods, references |
| `result_json` | `result.json` | Machine-readable envelope: summary counts + full gene/drug/enrichment data |

## Reference genome build

Both **GRCh37 and GRCh38 inputs are supported**. Diplotypes are called by
matching rsIDs, never by coordinate, so the same sample calls identically on
either build. `parse_and_profile` identifies the build from a five-SNP
coordinate panel (chromosome and position must both agree) and records it in
`profile.json`'s `ref_genome` field (also stated in the report):

| Detected | Behaviour |
|----------|-----------|
| `GRCh38` | Called normally |
| `GRCh37` | Called normally; the report notes positions are GRCh37 |
| `unknown_build` | **All genes withheld as Indeterminate.** Coordinates match neither build, so the file is corrupt, remapped, or annotated against an unsupported assembly, and its rsIDs cannot be trusted either |
| _(none)_ | No panel SNP carried a usable position; the build is not asserted |

`data/demo_patient.txt` is genuine GRCh37 23andMe data (Manuel Corpas's
public Corpasome genome, CC0) and stays on GRCh37 deliberately, so the
demo exercises the GRCh37 path.

## Dependencies

**Required**: Python >= 3.10, standard library only. See
[environment.yml](environment.yml).

**Network — `enrich_clinpgx` only.** This step queries the live ClinPGx
REST API (`https://api.clinpgx.org/v1`) for evidence levels behind the
drugs flagged AVOID/CAUTION. Everything else in this skill (`parse_and_profile`,
`lookup_drugs`, `report`'s CPIC classification logic) is entirely local —
genetic data never leaves the machine for those three steps, matching 1.x's
"local-first" guarantee.

The 1.x source reached ClinPGx by importing a sibling skill's Python module
directly (`sys.path` hack into `skills/clinpgx/`) with `requests`. Neither
choice carries over: cross-skill Python imports don't fit the
one-step-one-script DAG model (see `skills/drug_photo/SKILL.md`'s "Port
status" section for the same argument made the other direction), and this
worktree's `skills/` only has `gwas_lookup` as a peer at port time — no
`skills/clinpgx` to import even if the model fit. `enrich_clinpgx.py` is
instead a standalone client over `urllib.request` (stdlib), following
`skills/gwas_lookup/scripts/fetch_api.py`'s "hit a public REST API, degrade
gracefully offline" precedent already established in this repo.

**Why `enrich_clinpgx` is a required step, not `optional: true`, and how
that stays offline-safe.** `optional-steps-proposal.md`'s design — and a
`clawbio skip` verb — were assumed available going into this port, but this
worktree's `clawbio` CLI does not implement them (`clawbio/pipeline.py`'s
`Step` dataclass has no `optional` field; `clawbio/commands.py` has no
`cmd_skip`; confirmed by inspection before writing this yaml). Declaring
`enrich_clinpgx` skippable here would be a no-op at best. So instead the
network dependency is made non-blocking at the *script* level: every
ClinPGx call is wrapped exactly like `fetch_api.py`'s pattern — on failure,
that gene's contribution is a `status: "error"` stub, not a crash — and the
step always exits 0 with a valid (possibly empty) `clinpgx_enrichment.json`.
`report`'s "ClinPGx Evidence" section falls back to a one-line note when
the enrichment dict is empty rather than failing. **Net effect: the full
DAG completes end-to-end with no network access**, which is also what this
port's required validation run exercises (see below) — so no `--no-enrich`
toggle is needed the way 1.x had one; there's no conditional path in the
yaml to toggle, only a script that degrades on its own.

## Demo fixture

`data/demo_patient.txt` — Manuel Corpas's real 23andMe v5 chip export (23 of
the 32 panel SNPs present; the reporter handles missing SNPs gracefully),
copied verbatim from the 1.x skill directory. Runnable fully offline.

## Run

```bash
clawbio start skills/pharmgx_reporter --input patient_file=skills/pharmgx_reporter/data/demo_patient.txt

clawbio next                          # -> parse_and_profile
clawbio open parse_and_profile
# (run the printed command)
clawbio done parse_and_profile --output profile_json=.clawbio-run/out/profile.json

clawbio next                          # -> lookup_drugs
clawbio open lookup_drugs
clawbio done lookup_drugs --output drug_recommendations_json=.clawbio-run/out/drug_recommendations.json

clawbio next                          # -> enrich_clinpgx
clawbio open enrich_clinpgx
clawbio done enrich_clinpgx --output clinpgx_enrichment_json=.clawbio-run/out/clinpgx_enrichment.json

clawbio next                          # -> report
clawbio open report
clawbio done report \
  --output report_md=.clawbio-run/out/report.md \
  --output result_json=.clawbio-run/out/result.json

clawbio bundle
```

## Single-drug mode (`dosage_card.py`) — not a DAG step

1.x's `pharmgx_reporter.py --drug <name>` exits early with one dosage card
instead of the full report — a different *mode* of the tool, not a stage of
this DAG (`pipeline.yaml` v1 has no conditionals to branch on whether
`--drug` was passed; see `CLAUDE.md`'s "no Turing-complete YAML" rule).
`scripts/dosage_card.py` ports that mode faithfully as a standalone script,
invoked directly rather than through `clawbio open`/`done`:

```bash
python3 skills/pharmgx_reporter/scripts/dosage_card.py \
  --input skills/pharmgx_reporter/data/demo_patient.txt --drug Plavix

python3 skills/pharmgx_reporter/scripts/dosage_card.py \
  --input skills/pharmgx_reporter/data/demo_patient.txt --drug codeine --dose 30mg
```

This is what `skills/drug_photo/SKILL.md` describes chaining into: an agent
resolves a drug name via vision, then runs this lookup against real
genotype data, independent of any `clawbio` lifecycle.

## Omitted from this port

- **HTML report** (1.x's `clawbio.common.html_report.HtmlReportBuilder` /
  `generate_html_report()`). Cosmetic/presentational layer on top of the
  markdown report this port keeps faithfully. `report_md` + `result_json`
  matches the convention already used by `skills/gwas_lookup` in this repo.
- **ClinPGx guideline-table HTML parsing** (1.x's `extract_phenotype_recs()`
  / `clawbio.common.rec_shortener`, which built per-drug prose
  recommendation text from CPIC/DPWG guideline tables). The evidence-level/
  verified/sources fields it decorated *are* ported (see `enrich_clinpgx.py`
  and `report.py`'s "ClinPGx Evidence" section); the HTML-table text
  extraction on top of them is not.
- **iCloud Drive staging** (`clawbio.common.parsers.stage_from_icloud`) and
  **MyHeritage/VCF parsing** — the 1.x shared parser module handles both,
  but this skill's own `SKILL.md` only ever documented 23andMe/AncestryDNA
  as supported input formats, so `pgx_common.py`'s inlined parser is
  trimmed to match.

## Safety

- **Local-first for genetic data**: `parse_and_profile`, `lookup_drugs`,
  and `report` never make a network call. Only `enrich_clinpgx` does, and
  it sends gene/drug names only — never raw genotype data.
- **CPIC-grounded**: All gene-drug mappings trace to published CPIC
  guidelines (cpicpgx.org). No hallucinated associations — only the 32
  validated SNPs are used.
- Every report includes the ClawBio medical disclaimer (see `pgx_common.DISCLAIMER`).

## Citations

- [CPIC Guidelines](https://cpicpgx.org/) — Clinical Pharmacogenetics Implementation Consortium
- [FDA Table of Pharmacogenomic Biomarkers](https://www.fda.gov/drugs/science-and-research-drugs/table-pharmacogenomic-biomarkers-drug-labeling) — FDA-approved PGx drug labels
- [ClinPGx](https://www.clinpgx.org/) (formerly PharmGKB) — evidence-level source for `enrich_clinpgx`
