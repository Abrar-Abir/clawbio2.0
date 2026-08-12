# profile_report

Unified personal genomic profile report: reads a populated PatientProfile JSON and synthesizes results from other ClawBio skills (`pharmgx`, `nutrigx`, `prs`, `compare`) into a single "Your Genomic Profile" markdown document, with an executive summary and cross-domain insights (e.g. a gene like CYP1A2 appearing in both pharmacogenomics and nutrigenomics results). Port of ClawBio 1.x [`profile-report`](https://github.com/ClawBio/ClawBio/tree/main/skills/profile-report).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
synthesize_report
```

One step. The 1.x script (`profile_report.py`) is pure presentation over
already-computed data: load profile → render each skill's section → detect
cross-domain gene overlaps → assemble executive summary → write
`profile_report.md` + `result.json`. It never re-computes or fetches
anything, so there's no separable analysis stage to fan out to — the same
"multiple emits, one step" pattern used by `claw_ancestry_pca` and
`rnaseq_de`.

## Inputs

| Name | Required | Description |
|---|---|---|
| `profile` | yes | Path to a PatientProfile JSON file (see shape below) |

### PatientProfile JSON shape

`profile_report` does not itself compute biological results — its input is
a JSON document that *aggregates* other skills' `result.json` outputs under
a `skill_results` key. Top-level required fields: `metadata`, `genotypes`.
`ancestry` and `skill_results` are optional (missing `skill_results` is
treated as "no skills run yet" and the report degrades gracefully, showing
placeholder sections).

```jsonc
{
  "metadata": {
    "patient_id": "PT001",
    "input_file": "patient_raw.txt",
    "checksum": "sha256-hex-of-source-upload",
    "upload_date": "2026-01-01T00:00:00+00:00"
  },
  "genotypes": {
    "rs762551": {"chrom": "15", "pos": 75041917, "genotype": "AC", "allele1": "A", "allele2": "C"}
    // ... one entry per SNP
  },
  "ancestry": null,
  "skill_results": {
    // any subset of: pharmgx, nutrigx, prs, compare — each keyed by skill
    // name, each value the *envelope* that skill's own result.json wrote
    // (run_at + data.{skill,version,completed_at,input_checksum,summary,data}).
    "pharmgx": {
      "run_at": "2026-01-01T00:00:00+00:00",
      "data": {
        "skill": "pharmgx",
        "version": "0.2.0",
        "summary": {"genes_profiled": 2, "drugs_avoid": 1, "drugs_caution": 2, "drugs_standard": 2},
        "data": {
          "gene_profiles": {"CYP2D6": {"diplotype": "*4/*4", "phenotype": "Poor Metabolizer"}},
          "drug_recommendations": {"avoid": [], "caution": [], "standard": [], "indeterminate": []}
        }
      }
    }
    // "nutrigx", "prs", "compare" follow the same run_at/data.summary/data.data shape
  }
}
```

Each `skill_results.<skill>.data.data` payload has its own internal shape
(gene tables for `pharmgx`, PGS score lists for `prs`, IBS/ancestry blocks
for `compare`, domain risk scores for `nutrigx`) — see
`scripts/profile_report.py`'s `render_*_section` functions for the exact
keys each renderer reads. Sections for skills missing from `skill_results`
render as `_Not yet assessed._` placeholders rather than erroring.

## Outputs (emits)

| Emit | Path under `{out}` | Description |
|---|---|---|
| `report_md` | `profile_report.md` | Unified markdown report: header, executive summary, cross-domain insights (if 2+ skills present), per-skill sections, methods, disclaimer |
| `result_json` | `result.json` | Machine-readable envelope: patient id, skills completed/missing, genotype count |

## Dependencies

- Python >= 3.10, standard library only (`json`, `argparse`, `pathlib`, `datetime`) — see [environment.yml](environment.yml).

## Demo fixture

`data/demo_full_profile.json` (38 KB) — copied verbatim from the 1.x
repo's bundled `demo_full_profile.json`, which the 1.x `--demo` flag
pointed at. Real (not synthetic) PatientProfile JSON for patient `DEMO001`
with `skill_results` populated for all four skills (`pharmgx`, `nutrigx`,
`prs`, `compare`) and 30 genotyped SNPs, exercising every section renderer
and the cross-domain insight detector end to end.

## Run

```bash
clawbio start skills/profile_report \
  --input profile=skills/profile_report/data/demo_full_profile.json

clawbio next                     # -> synthesize_report
clawbio open synthesize_report
# (run the printed command)
clawbio done synthesize_report \
  --output report_md=.clawbio-run/out/profile_report.md \
  --output result_json=.clawbio-run/out/result.json

clawbio bundle
```
