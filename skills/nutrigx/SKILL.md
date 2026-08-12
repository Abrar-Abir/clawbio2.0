# nutrigx

Personalised nutrition report from consumer genetic data (23andMe, AncestryDNA, MyHeritage, or VCF): interrogates a curated panel of 28 nutritionally-relevant SNPs and translates genotype calls into per-nutrient-domain risk scores and dietary/supplementation guidance, all computed locally. Port of ClawBio 1.x [`nutrigx`](https://github.com/ClawBio/ClawBio/tree/main/skills/nutrigx).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
parse_input -> extract_genotypes -> score_variants -> generate_report
```

4 steps, linear (no fan-out/fan-in). 1.x's `nutrigx.py` entrypoint calls
four already-modular functions in sequence — `parse_input.parse_genetic_file`,
`extract_genotypes.extract_snp_genotypes`, `score_variants.compute_nutrient_risk_scores`,
`generate_report.generate_report` — each a pure function over plain dicts,
with a real producer/consumer dependency chain (each stage's output is the
next stage's input) rather than one monolithic call. Every intermediate
value is a small, already-JSON-serialisable dict (`{rsid: genotype}`,
per-SNP call records, per-domain scores), so splitting these into real DAG
steps with JSON file handoffs required no new serialisation logic — this
mirrors `claw_metagenomics`'s reasoning for splitting a 1.x script into
independent stages, just linear here since these stages are true
producer/consumer links, not parallel siblings.

`extract_genotypes` also carries 1.x's "0 panel SNPs matched" fatal check
(exits non-zero) — this is the natural fail-fast point in the DAG, since
panel coverage can only be evaluated once genotypes are extracted, matching
where 1.x checked it (immediately after extraction, before scoring).

## Inputs

| Name | Required | Description |
|---|---|---|
| `genetic_data` | yes | Path to a 23andMe `.txt`/`.csv`, AncestryDNA `.csv`, MyHeritage `.csv`, or standard `.vcf` file. Format is auto-detected from the file header/extension (1.x's `--format` override is not exposed as a pipeline input — see below). |

`--format` (`23andme`/`ancestry`/`myheritage`/`vcf`/`auto`) and `--panel`
(custom SNP panel path) are still available as direct flags on
`scripts/parse_input.py` / `scripts/extract_genotypes.py` for manual use,
but are not wired into `pipeline.yaml` as inputs: `pipeline.yaml` has no
optional-input mechanism (see `CLAUDE.md`'s "no Turing-complete YAML"
constraint and `claw_ancestry_pca`'s `SKILL.md` for the same tradeoff), so
an input that might not be supplied would leave `{format}` unresolved at
`open` time. Auto-detection covers all four formats reliably from file
headers, so this doesn't reduce functionality for the DAG's happy path.

## Outputs (emits)

| Emit | Step | Path (under `{out}`) | Description |
|---|---|---|---|
| `genotype_table_json` | `parse_input` | `genotype_table.json` | `{rsid: genotype_string}` |
| `snp_calls_json` | `extract_genotypes` | `snp_calls.json` | Per-SNP status/genotype/risk_count records |
| `risk_scores_json` | `score_variants` | `risk_scores.json` | Per-nutrient-domain composite scores (0-10) + category |
| `report_md` | `generate_report` | `nutrigx_report.md` | Executive summary, per-domain findings, recommendations |
| `radar_png` | `generate_report` | `nutrigx_radar.png` | Radar chart of nutrient risk profile |
| `heatmap_png` | `generate_report` | `nutrigx_heatmap.png` | Gene x nutrient risk heatmap |
| `result_json` | `generate_report` | `result.json` | Machine-readable summary + risk_scores/snp_calls envelope |

## Fidelity notes (read before relying on this port)

- **Figures always exist, even with sparse data.** 1.x's `_generate_figures()`
  silently skipped the radar chart when fewer than 3 nutrient domains had a
  score, and silently skipped the heatmap when there were no contributing
  SNPs. Under `clawbio done --output`, a declared `emits` key whose file is
  missing is a hard failure (see `pipeline-schema.md`) — there is no
  "produced fewer outputs than declared" escape hatch. `scripts/generate_report.py::generate_figures`
  keeps 1.x's plotting logic unchanged for the normal case, but writes a
  small placeholder PNG ("insufficient data") instead of skipping when the
  guard trips, so the step's four `emits` are always satisfiable regardless
  of input panel coverage.
- **`repro_bundle.py` dropped.** 1.x wrote its own `commands.sh` /
  `environment.yml` / `checksums.txt` / `provenance.json` per run. This
  repo's `clawbio bundle` is the authoritative, run-level reproducibility
  record; a per-skill duplicate would be redundant (same reasoning as
  `claw_metagenomics` and `rnaseq_de`'s ports).
- **`clawbio.common.*` not used.** 1.x's `nutrigx.py` imported
  `clawbio.common.parsers`/`report`/`checksums` — a shared library internal
  to the 1.x monorepo, not part of this port. `scripts/parse_input.py` uses
  the skill's own original (and functionally equivalent) parser instead;
  `scripts/generate_report.py` inlines a dependency-free `result.json`
  writer and SHA-256 helper. Neither pulls in `clawbio.common.audit`'s
  home-directory audit log, which has no place in a reproducible,
  sandboxed `clawbio` step.
- **`reportlab` dropped from `environment.yml`.** 1.x's frontmatter listed
  `reportlab` (for PDF export) as an install dependency, but no script in
  the skill imports or uses it — the report is Markdown-only. Omitted as
  dead weight, same reasoning as `claw_ancestry_pca` dropping `adjustText`.
- **Single-sample only.** `parse_vcf` reads the FORMAT/first-sample GT
  columns (column index 9); multi-sample VCFs are read as if the first
  sample were the only one, matching 1.x's behavior exactly (not a
  regression introduced by this port).

## Dependencies

Python >= 3.11, `pandas`, `numpy`, `matplotlib`, `seaborn` — see
[environment.yml](environment.yml). Stdlib-only for `parse_input.py` /
`extract_genotypes.py` / `score_variants.py`; `matplotlib`/`seaborn`/`pandas`/`numpy`
are required (not optional) by `generate_report.py`'s figure step.

## Demo fixture

`examples/demo_patient_23andme.csv` — a fixed, synthetic 23andMe-format file
covering all 28 panel SNPs (copied verbatim from the 1.x skill's
`tests/synthetic_patient.csv`, used there for deterministic pytest
assertions). **Not real patient data.** Runs the full pipeline with no
external downloads and exercises every risk category (Low/Moderate/Elevated)
across all 13 nutrient domains.

## Run

```bash
clawbio start skills/nutrigx \
  --input genetic_data=skills/nutrigx/examples/demo_patient_23andme.csv

clawbio next                        # -> parse_input
clawbio open parse_input            # prints the rendered command; run it yourself
clawbio done parse_input --output genotype_table_json=.clawbio-run/out/genotype_table.json

clawbio next                        # -> extract_genotypes
clawbio open extract_genotypes
clawbio done extract_genotypes --output snp_calls_json=.clawbio-run/out/snp_calls.json

clawbio next                        # -> score_variants
clawbio open score_variants
clawbio done score_variants --output risk_scores_json=.clawbio-run/out/risk_scores.json

clawbio next                        # -> generate_report
clawbio open generate_report
clawbio done generate_report \
  --output report_md=.clawbio-run/out/nutrigx_report.md \
  --output radar_png=.clawbio-run/out/nutrigx_radar.png \
  --output heatmap_png=.clawbio-run/out/nutrigx_heatmap.png \
  --output result_json=.clawbio-run/out/result.json

clawbio bundle
```

## Privacy

All computation runs locally. No genetic data is transmitted. Report and
`result.json` outputs contain only gene names, SNP IDs, and risk categories
— no raw genotype strings are echoed into the Markdown report body (they do
appear in `snp_calls.json`/`result.json` for programmatic use, same as 1.x).

## Safety

> ClawBio is a research and educational tool. It is not a medical device and does not provide clinical diagnoses. These are polygenic risk indicators based on common variants, not diagnostic findings. Rare pathogenic variants (e.g. MTHFR compound heterozygosity with high homocysteine) require clinical confirmation. Consult a registered dietitian or clinical geneticist before making significant dietary changes or starting supplements.

## Citations

See the curated SNP panel and reference list in the upstream 1.x
[`SKILL.md`](https://github.com/ClawBio/ClawBio/tree/main/skills/nutrigx) —
Corbin & Ruczinski 2023, Fenech et al. 2011, Stover 2006, Phillips 2013,
Minihane et al. 2015, Frayling et al. 2007, Pare et al. 2010, Tanaka et al.
2009, Cornelis et al. 2006.
