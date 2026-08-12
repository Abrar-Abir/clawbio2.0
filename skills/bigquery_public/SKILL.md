# bigquery_public

Read-only SQL bridge to BigQuery public datasets: validates queries as SELECT/WITH-only, applies cost safeguards (dry-run, max-bytes-billed), and writes local report/CSV/JSON outputs. Port of ClawBio 1.x [`bigquery-public`](https://github.com/ClawBio/ClawBio/tree/main/skills/bigquery-public).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
run_demo_query
```

One step. `scripts/bigquery_public.py` is a single coherent CLI entrypoint —
it internally branches between `--demo`, live `--query`/`--input`, and
schema-discovery (`--list-datasets`/`--list-tables`/`--describe`) modes based
on which flags are passed, but that branching is Python `argparse` logic
inside the script, not YAML conditionals. `pipeline.yaml` fixes the DAG's one
step to the `--demo` invocation — see "Scope of this port" below for why.

## Inputs

None. The `--demo` invocation is fully self-contained: it reads the bundled
fixture in `data/` and needs no `--input` from `clawbio start`.

## Outputs (emits)

| Emit | Path under `{out}` | Description |
|---|---|---|
| `report_md` | `report.md` | Markdown summary: run metadata, query, results preview |
| `results_csv` | `tables/results.csv` | Query result rows as CSV |
| `result_json` | `result.json` | Machine-readable summary + full row/column/job-metadata envelope |

The script also writes its own `reproducibility/` subdirectory
(`commands.sh`, `query.sql`, `job_metadata.json`, `provenance.json`,
`environment.yml`) inside `{out}` — this is 1.x behavior kept as-is; it's
redundant with (not a replacement for) `clawbio bundle`'s run-level bundle,
and is not declared as a pipeline `emits` (same convention as
`skills/rnaseq_de` and `skills/claw_ancestry_pca`).

## Scope of this port: demo mode only in the DAG

The 1.x skill's real value is running arbitrary read-only SQL against
BigQuery public datasets (`--query`/`--input`), plus schema discovery
(`--list-datasets`, `--list-tables`, `--describe`). Both need GCP
credentials — Application Default Credentials for the Python client, or a
logged-in `bq` CLI as fallback (`scripts/bigquery_backends.py` tries ADC
first, then `bq`) — and live query results are not reproducible run-to-run
the way a fixture is. Neither is guaranteed inside a `clawbio start`
environment, and which mode to run is exactly the kind of runtime branching
`pipeline.yaml` cannot express (no `if:`/`when:`, no fan-out beyond declared
steps — see `CLAUDE.md`). So this `pipeline.yaml` fixes its one step to
`--demo`: offline, bundled fixture, deterministic, always available, no
cloud call.

Full CLI surface is still in `scripts/bigquery_public.py` and can be run
directly, outside the `clawbio` DAG, once GCP is configured:

```bash
# Live query (needs `gcloud auth application-default login` or a logged-in `bq`)
python3 skills/bigquery_public/scripts/bigquery_public.py \
  --query "SELECT corpus, word, word_count FROM \`bigquery-public-data.samples.shakespeare\` LIMIT 5" \
  --output /tmp/bigquery_public

# Schema discovery
python3 skills/bigquery_public/scripts/bigquery_public.py \
  --list-tables isb-cgc.TCGA_bioclin_v0 \
  --output /tmp/bigquery_tables
```

Query safety (read-only `SELECT`/`WITH` only, single-statement, keyword
denylist for `INSERT`/`UPDATE`/`DELETE`/`CREATE`/`MERGE`/`DROP`/etc.), cost
safeguards (`--dry-run`, `--max-bytes-billed`, `--max-rows`), and the
auth-fallback chain (Python ADC → `bq` CLI) are unchanged from 1.x — see
`scripts/bigquery_support.py::validate_read_only_sql` and
`scripts/bigquery_backends.py`.

## Dependencies

- Python >= 3.10, stdlib only, for the `--demo` path this pipeline runs.
- `google-cloud-bigquery>=3,<4` and `google-auth>=2,<3` (see
  [environment.yml](environment.yml)) — required only for live
  query/discovery modes run directly via `scripts/bigquery_public.py`, not
  for `clawbio start`/`next`/`open`/`done`/`bundle` against this
  `pipeline.yaml`. `bq` CLI is an optional fallback backend when ADC isn't
  configured.

## Demo fixture

`data/demo_query.sql` + `data/demo_result.json` — copied verbatim from the
1.x skill's `demo/demo_query.sql` / `demo/demo_result.json` (top-5 word
counts from `bigquery-public-data.samples.shakespeare`, Hamlet). Both files
are under 1 KB.

## Run

```bash
clawbio start skills/bigquery_public
clawbio next                    # -> run_demo_query
clawbio open run_demo_query
# (run the printed command)
clawbio done run_demo_query \
  --output report_md=.clawbio-run/out/report.md \
  --output results_csv=.clawbio-run/out/tables/results.csv \
  --output result_json=.clawbio-run/out/result.json

clawbio bundle
```
