# ukb_navigator

Semantic search across UK Biobank's 12,000+ data fields and publications — find the right variables for a research question via ChromaDB embeddings over the UKB schema. Port of ClawBio 1.x [`ukb-navigator`](https://github.com/ClawBio/ClawBio/tree/main/skills/ukb-navigator).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
run_demo_search
```

One step. `scripts/ukb_navigator.py` is a single coherent CLI entrypoint —
it internally branches between `--demo`, live `--query`/`--field` search,
and one-time `--embed` schema indexing based on which flags are passed, but
that branching is Python `argparse` logic inside the script, not YAML
conditionals. `pipeline.yaml` fixes the DAG's one step to the `--demo`
invocation — see "Scope of this port" below for why.

## Inputs

None. The `--demo` invocation is fully self-contained: it searches a
hardcoded pre-cached result set (`DEMO_RESULTS` in the script, for the query
"blood pressure and hypertension") and needs no `--input` from `clawbio
start`, no schema file, and no embedding call.

## Outputs (emits)

| Emit | Path under `{out}` | Description |
|---|---|---|
| `report_md` | `report.md` | Markdown report: query, date, match count, ranked matches with similarity scores |
| `matched_fields_csv` | `matched_fields.csv` | Structured table of matches (rank, similarity, source, text) |

The script also writes its own `reproducibility/commands.sh` inside `{out}`
— this is 1.x behavior kept as-is; it's redundant with (not a replacement
for) `clawbio bundle`'s run-level bundle, and is not declared as a pipeline
`emits` (same convention as `skills/rnaseq_de`, `skills/claw_ancestry_pca`,
and `skills/bigquery_public`).

## Scope of this port: demo mode only in the DAG

The 1.x skill's real value is semantic search over the full UK Biobank data
schema: `--embed` indexes a `ukb_schema.csv` (the UKB data showcase export,
12,000+ fields) plus an optional `schema_27.txt` into a persistent ChromaDB
collection, then `--query`/`--field` searches it. Three things make that
unsuitable as the DAG's step:

1. **A schema file this repo doesn't have.** `ukb_schema.csv` is a UKB data
   showcase export — publicly downloadable from the UK Biobank Data
   Showcase, but not shipped in the 1.x repo either (no `ukb_schema.csv` or
   `schema_27.txt` exists anywhere under `ClawBio/skills/ukb-navigator/`).
   There is no fixture file to copy — 1.x's own `--demo` path doesn't read
   one either; it returns a hardcoded Python list (`DEMO_RESULTS`, 8
   entries) baked directly into `ukb_navigator.py`. That's what this port's
   one step calls.
2. **A vector database this sandbox can't guarantee.** `--embed` requires
   `chromadb` (not in this environment by default) and writes a persistent
   on-disk collection (`embeddings/` next to the script by default) — state
   that would need to survive between pipeline steps and isn't
   reproducible/deterministic the way a bundled fixture is.
3. **Optional external embeddings.** If `VOYAGE_API_KEY` is set, embedding
   and query both call the Voyage AI API (`voyageai` package); otherwise
   ChromaDB's bundled default embedder is used locally. Either way this is
   a runtime choice, not something `pipeline.yaml` can express.

Choosing embed vs. query vs. demo is exactly the kind of runtime branching
`pipeline.yaml` cannot express (no `if:`/`when:`, no fan-out beyond declared
steps — see `CLAUDE.md`). So this `pipeline.yaml` fixes its one step to
`--demo`: offline, zero dependencies, deterministic, always available, no
database or network call. This mirrors how `skills/bigquery_public` scoped
its DAG to `--demo` mode because live BigQuery access needs credentials
this sandbox lacks.

Full CLI surface is still in `scripts/ukb_navigator.py` and can be run
directly, outside the `clawbio` DAG, once a schema file and `chromadb` are
available:

```bash
# One-time: embed a UKB schema export into ChromaDB
pip install chromadb
python3 skills/ukb_navigator/scripts/ukb_navigator.py \
  --embed /path/to/ukb_schema.csv --schema-txt /path/to/schema_27.txt \
  --db-path /tmp/ukb_embeddings

# Then: live semantic search against that collection
python3 skills/ukb_navigator/scripts/ukb_navigator.py \
  --query "blood biomarkers related to inflammation" \
  --db-path /tmp/ukb_embeddings --output /tmp/ukb_report

# Direct field ID lookup
python3 skills/ukb_navigator/scripts/ukb_navigator.py \
  --field 21001 --db-path /tmp/ukb_embeddings --output /tmp/ukb_field
```

## Dependencies

- Python >= 3.10, stdlib only, for the `--demo` path this pipeline runs.
  `--demo` never imports `chromadb` or `voyageai` — both are lazily
  imported inside functions the `--demo` branch never calls (see
  `scripts/ukb_navigator.py::_get_collection` / `_get_embed_fn`).
- `chromadb>=0.4` (see [environment.yml](environment.yml)) — required only
  for `--embed`/`--query`/`--field` run directly via
  `scripts/ukb_navigator.py`, not for `clawbio start`/`next`/`open`/
  `done`/`bundle` against this `pipeline.yaml`.
- `voyageai` — optional, only used if `VOYAGE_API_KEY` is set; live search
  otherwise falls back to ChromaDB's bundled default embedder.
- A UK Biobank schema export (`ukb_schema.csv`, optionally `schema_27.txt`)
  — required only for `--embed`. Publicly available from the UK Biobank
  Data Showcase; not bundled in either the 1.x or this repo (see "Scope of
  this port" above). Not required for actual patient-level UKB data access
  — this skill only searches public field/category metadata.

## Demo data

No separate fixture file: the `--demo` path returns `DEMO_RESULTS`, a
hardcoded list of 8 pre-ranked matches (systolic/diastolic BP fields,
hypertension medication/diagnosis fields) baked directly into
`scripts/ukb_navigator.py`, unchanged from 1.x. Nothing to copy into
`data/` — the script itself is the fixture.

## Run

```bash
clawbio start skills/ukb_navigator
clawbio next                     # -> run_demo_search
clawbio open run_demo_search
# (run the printed command)
clawbio done run_demo_search \
  --output report_md=.clawbio-run/out/report.md \
  --output matched_fields_csv=.clawbio-run/out/matched_fields.csv

clawbio bundle
```
