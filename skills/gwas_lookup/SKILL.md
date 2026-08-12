# gwas_lookup

Federated variant lookup: 11-step DAG querying Ensembl, EBI GWAS, Open Targets, PheWeb (UKB/FinnGen/BBJ), GTEx, EBI eQTL Catalogue. Port of ClawBio 1.x [`gwas-lookup`](https://github.com/ClawBio/ClawBio/tree/main/skills/gwas-lookup).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
resolve_variant (Ensembl)
├─ gwas_catalog
├─ open_targets
├─ open_targets_credsets
├─ pheweb_ukb
├─ finngen
├─ pheweb_bbj
├─ gtex
└─ eqtl_catalogue
└─ merge → report
```

11 steps. 8 fetches have `prereqs: [resolve_variant]` + `requires: {variant_json: present}`. `merge` unblocks when all 8 emit.

## Inputs

| Name | Required | Description |
|---|---|---|
| `rsid` | yes | dbSNP rsID, e.g. `rs3798220` |

## Demo mode

Cache-first: `data/demo_{rsid}.json` if present; else live API. Repo ships `data/demo_rs3798220.json` (bundled fixture). Network failures degrade gracefully to error stubs.

## Dependencies

Python ≥ 3.10 only — uses `urllib.request` from the stdlib. No `requests`,
no Biopython, no conda env.

## Run

```bash
clawbio start skills/gwas_lookup --input rsid=rs3798220
clawbio next / open / done  # loop until bundle
clawbio bundle
```

After `resolve_variant` completes, 8 fetches are pending siblings (run sequentially or parallel). `clawbio next` returns in YAML order; CLI enforces prereqs, not sibling order.
