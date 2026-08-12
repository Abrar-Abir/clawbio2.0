# marker_dominance_mapper

Deterministic marker-dominance region mapping from a spot-level marker count CSV: assigns each spot an immune/tumor/stromal/proliferative label from its dominant marker, flags hotspots, and renders a report, tables, and an SVG spot map. Port of ClawBio 1.x [`marker-dominance-mapper`](https://github.com/ClawBio/ClawBio/tree/main/skills/marker-dominance-mapper).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle.

## DAG

```
map_spots
```

Single step, six emits. The 1.x script is one CLI invocation that both computes the mapping and writes every output file (`report.md`, `result.json`, two tables, one SVG figure, one command trace) — a single-invocation script gets a single-step `pipeline.yaml` with multiple `emits`, not a fabricated multi-step DAG.

## Inputs

| Name | Required | Description |
|---|---|---|
| `input_file` | yes | Spot-level marker count CSV with columns `spot_id, x, y, total_counts, EPCAM, PTPRC, COL1A1, MKI67`. Pass the bundled `data/demo_marker_counts.csv` for a synthetic six-spot demo run. |

## Algorithm

- **Region**: the highest of `EPCAM`, `PTPRC`, `COL1A1`, `MKI67` per spot determines the label — `PTPRC` → `immune_edge`, `EPCAM` → `tumor_core`, `COL1A1` → `stromal_zone`, `MKI67` → `proliferative_core`.
- **Hotspot**: `tumor_core` spots and `MKI67`-dominant `proliferative_core` spots are flagged (no mechanical median threshold).
- **Coordinates**: `x`/`y` place spots in the SVG only; they never affect region or hotspot assignment.

## Dependencies

Python 3.10+ standard library only — `csv`, `json`, `argparse`, `pathlib`. No network calls, no third-party packages.

## Run

```bash
clawbio start skills/marker_dominance_mapper \
  --input input_file=skills/marker_dominance_mapper/data/demo_marker_counts.csv
clawbio next / open / done  # loop until bundle
clawbio bundle
```

`open map_spots` prints the rendered `python3 … --input … --output <out-dir>` command; run it, then report each emit's path back with `clawbio done map_spots --output report_md=<out-dir>/report.md --output result_json=<out-dir>/result.json --output mapped_spots_csv=<out-dir>/tables/mapped_spots.csv --output region_summary_csv=<out-dir>/tables/region_summary.csv --output marker_map_svg=<out-dir>/figures/marker_map.svg --output commands_sh=<out-dir>/reproducibility/commands.sh`.

## Outputs

- `report.md` — markdown report: per-spot table (region, hotspot, marker counts) + interpretation + disclaimer.
- `result.json` — machine-readable spots, region summary, disclaimer.
- `tables/mapped_spots.csv` — per-spot region + hotspot flag.
- `tables/region_summary.csv` — per-region spot count + mean `total_counts`.
- `figures/marker_map.svg` — dependency-free SVG coordinate map, colored by region.
- `reproducibility/commands.sh` — command trace written by the script itself (independent of `clawbio bundle`'s own `commands.sh`).

## Scope

Marker dominance only — no spatial-neighbour analysis, autocorrelation, image registration, label transfer, or clinical pathology. Regions are computational labels, not diagnoses; every report carries the ClawBio disclaimer.
