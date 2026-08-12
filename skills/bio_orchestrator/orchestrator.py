#!/usr/bin/env python3
"""Bio Orchestrator: routes bioinformatics requests to specialised ClawBio 2.0 skills.

Usage:
    python orchestrator.py --input <file_or_query> [--skill <skill_name>] [--output <dir>]
    python orchestrator.py --skills gwas_lookup,equity_scorer --output <dir>
    python orchestrator.py --list-skills

This is the supporting Python code for the Bio Orchestrator skill (see SKILL.md
in this directory). It handles file-type detection, keyword routing, and
multi-skill planning.

**Advisory only.** Per CLAUDE.md's "the CLI orchestrates, the agent executes,
neither improvises" contract, this script never invokes `clawbio` or a skill's
scripts itself -- it prints a routing decision and, when the target skill has
been ported (see `skills/`), the exact `clawbio start ...` command (or script
invocation) the agent should run next. ClawBio 1.x's `orchestrator.py` shelled
out to a `run_skill()` helper in a top-level `clawbio.py` runner and a
`SKILL_REGISTRY_MAP` indirection layer; neither exists in 2.0 (2.0's `clawbio`
is the DAG CLI package, a different thing with the same name), so that
dispatch machinery was dropped rather than faithfully ported. See SKILL.md's
"Differences from ClawBio 1.x" section for the full list of adaptations.
"""

from __future__ import annotations

from pathlib import Path
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from typing import Dict, List, Optional

# ---------------------------------------------------------------------------
# File-type routing
#
# Destination values below are ClawBio 2.0 skill-directory slugs
# (skills/<snake_case_name>/), converted mechanically from the 1.x
# kebab-case skill names (e.g. "equity-scorer" -> "equity_scorer"). This is a
# naming-convention update only -- the routing signals themselves (which
# extension/keyword maps to which skill) are unchanged from 1.x. Most of
# these skills have NOT been ported to skills/ yet; `skill_kind()` /
# `recommend_invocation()` below detect that and say so rather than assuming
# the directory exists.
# ---------------------------------------------------------------------------

EXTENSION_MAP: dict[str, str] = {
    ".vcf": "equity_scorer",
    ".vcf.gz": "equity_scorer",
    ".fastq": "seq_wrangler",
    ".fastq.gz": "seq_wrangler",
    ".fq": "seq_wrangler",
    ".fq.gz": "seq_wrangler",
    ".bam": "seq_wrangler",
    ".cram": "seq_wrangler",
    ".pdb": "struct_predictor",
    ".cif": "struct_predictor",
    ".h5ad": "scrna_orchestrator",
    ".mtx": "scrna_orchestrator",
    ".mtx.gz": "scrna_orchestrator",
    ".pkl": "methylation_clock",
    ".pickle": "methylation_clock",
    ".csv": "equity_scorer",  # default for tabular; inspect headers
    ".tsv": "equity_scorer",
    ".png": "data_extractor",
    ".jpg": "data_extractor",
    ".jpeg": "data_extractor",
    ".tiff": "data_extractor",
    ".tif": "data_extractor",
}

KEYWORD_MAP: dict[str, str] = {
    "illumina connected analytics": "illumina_bridge",
    "connected analytics": "illumina_bridge",
    "sample sheet": "illumina_bridge",
    "samplesheet": "illumina_bridge",
    "basespace": "illumina_bridge",
    "dragen": "illumina_bridge",
    "illumina": "illumina_bridge",
    "scvi": "scrna_embedding",
    "scanvi": "scrna_embedding",
    "batch correction": "scrna_embedding",
    "batch integration": "scrna_embedding",
    "integration": "scrna_embedding",
    "latent": "scrna_embedding",
    "embedding": "scrna_embedding",
    "x_scvi": "scrna_orchestrator",
    "integrated.h5ad": "scrna_orchestrator",
    "integrated h5ad": "scrna_orchestrator",
    "diversity": "equity_scorer",
    "equity": "equity_scorer",
    "heim": "equity_scorer",
    "heterozygosity": "equity_scorer",
    "fst": "equity_scorer",
    "variant annotation": "vcf_annotator",
    "annotate variant": "vcf_annotator",
    "variant": "vcf_annotator",
    "annotate": "vcf_annotator",
    "vep": "vcf_annotator",
    "structure": "struct_predictor",
    "alphafold": "struct_predictor",
    "fold": "struct_predictor",
    "single-cell": "scrna_orchestrator",
    "scrna": "scrna_orchestrator",
    "cluster": "scrna_orchestrator",
    "literature": "lit_synthesizer",
    "pubmed": "lit_synthesizer",
    "papers": "lit_synthesizer",
    "fastq": "seq_wrangler",
    "alignment": "seq_wrangler",
    "qc": "seq_wrangler",
    "reproducible": "repro_enforcer",
    "nextflow": "repro_enforcer",
    "singularity": "repro_enforcer",
    "conda": "repro_enforcer",
    "labstep": "labstep",
    "clinpgx": "clinpgx",
    "gene-drug pair": "clinpgx",
    "gene drug pair": "clinpgx",
    "cpic guideline": "clinpgx",
    "drug label": "clinpgx",
    "pharmgkb": "clinpgx",
    "clinical annotation": "clinpgx",
    "compare": "genome_compare",
    "corpasome": "genome_compare",
    "ibs": "genome_compare",
    "dna in common": "genome_compare",
    "george church": "genome_compare",
    "genome comparison": "genome_compare",
    "prs": "gwas_prs",
    "polygenic": "gwas_prs",
    "risk score": "gwas_prs",
    "polygenic risk": "gwas_prs",
    "just-prs": "just_prs_mcp",
    "gwas lookup": "gwas_lookup",
    "variant lookup": "gwas_lookup",
    "rs lookup": "gwas_lookup",
    "rsid": "gwas_lookup",
    "look up rs": "gwas_lookup",
    "lookup rs": "gwas_lookup",
    "phewas": "gwas_lookup",
    "gwas": "gwas_lookup",
    "profile report": "profile_report",
    "personal profile": "profile_report",
    "my profile": "profile_report",
    "genomic profile": "profile_report",
    "digitize": "data_extractor",
    "extract data": "data_extractor",
    "plot data": "data_extractor",
    "figure data": "data_extractor",
    "read chart": "data_extractor",
    "bar chart": "data_extractor",
    "scatter plot": "data_extractor",
    "meta-analysis": "data_extractor",
    "bioconductor": "bioconductor_bridge",
    "biocmanager": "bioconductor_bridge",
    "summarizedexperiment": "bioconductor_bridge",
    "singlecellexperiment": "bioconductor_bridge",
    "genomicranges": "bioconductor_bridge",
    "variantannotation": "bioconductor_bridge",
    "annotationhub": "bioconductor_bridge",
    "experimenthub": "bioconductor_bridge",
    "what package should i use": "bioconductor_bridge",
    "which bioconductor package": "bioconductor_bridge",
    "set up bioconductor": "bioconductor_bridge",
    "setup bioconductor": "bioconductor_bridge",
    "visualize de results": "diff_visualizer",
    "visualise de results": "diff_visualizer",
    "flow": "flow_bio",
    "flow.bio": "flow_bio",
    "flow bio": "flow_bio",
    "flow pipeline": "flow_bio",
    "flow sample": "flow_bio",
    "flow execution": "flow_bio",
    "run on flow": "flow_bio",
    "flow upload": "flow_bio",
    "de visualization": "diff_visualizer",
    "differential expression visualization": "diff_visualizer",
    "marker heatmap": "diff_visualizer",
    "marker dotplot": "diff_visualizer",
    "top genes heatmap": "diff_visualizer",
    "differential expression": "rnaseq_de",
    "deseq2": "rnaseq_de",
    "pydeseq2": "rnaseq_de",
    "bulk rna": "rnaseq_de",
    "rna-seq": "rnaseq_de",
    "volcano plot": "rnaseq_de",
    "ma plot": "rnaseq_de",
    "contrast": "rnaseq_de",
    "count matrix": "rnaseq_de",
    "epigenetic age": "methylation_clock",
    "methylation": "methylation_clock",
    "methylation clock": "methylation_clock",
    "dna methylation": "methylation_clock",
    "pyaging": "methylation_clock",
    "horvath": "methylation_clock",
    "altumage": "methylation_clock",
    "grimage": "methylation_clock",
    "dunedinpace": "methylation_clock",
    "geo accession": "methylation_clock",
    "gse": "methylation_clock",
}

# skills/bio_orchestrator/orchestrator.py -> parent.parent == skills/
SKILLS_DIR = Path(__file__).resolve().parent.parent

SCRNA_LATENT_ARTIFACT_TERMS = (
    "x_scvi",
    "integrated.h5ad",
    "integrated h5ad",
    "after scvi",
    "after scvi embedding",
)
SCRNA_DOWNSTREAM_TERMS = (
    "marker",
    "markers",
    "annotation",
    "annotate",
    "celltypist",
    "contrastive",
    "cluster",
    "clustering",
)
SCRNA_EMBEDDING_TERMS = (
    "scvi",
    "latent",
    "embedding",
    "integration",
    "batch correction",
    "batch integration",
)

ILLUMINA_SAMPLE_SHEET_NAMES = {"samplesheet.csv"}
ILLUMINA_VCF_SUFFIXES = {".vcf", ".vcf.gz"}
PRS_INTENT_TERMS = ("prs", "polygenic risk", "risk score", "absolute risk")
PRS_VCF_TERMS = ("vcf", "wgs", "whole genome")
# Intents that own the query outright. A risk score mentioned alongside any of
# these is a secondary ask, so PRS routing must not claim it: doing so hijacks
# the annotation, clinical-reporting and pipeline skills.
PRS_COMPETING_TERMS = (
    "annotate", "annotation", "acmg", "clinvar", "classify", "classification",
    "pathogenic", "clinical report", "variant report",
    "sarek", "nf-core", "nfcore", "nextflow", "rnaseq", "rna-seq",
    "scrna", "single cell", "single-cell", "10x", "fastq", "align", "call variants",
    "variant calling",
)
PRS_DTC_TERMS = ("23andme", "ancestrydna", "ancestry dna", "dtc", "genotype file")


# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------

def _looks_like_illumina_bundle(filepath: Path) -> bool:
    """Heuristic detection for DRAGEN-style export directories."""

    if not filepath.exists() or not filepath.is_dir():
        return False
    has_sample_sheet = any(
        candidate.is_file() and candidate.name.lower() in ILLUMINA_SAMPLE_SHEET_NAMES
        for candidate in filepath.rglob("*")
    )
    has_vcf = any(
        candidate.is_file() and "".join(candidate.suffixes).lower() in ILLUMINA_VCF_SUFFIXES
        for candidate in filepath.rglob("*")
    )
    return has_sample_sheet and has_vcf


def detect_skill_from_file(filepath: Path) -> str | None:
    """Determine which skill handles a given file based on extension."""
    if filepath.is_dir():
        if _looks_like_illumina_bundle(filepath):
            return "illumina_bridge"
        return None
    if filepath.name.lower() in ILLUMINA_SAMPLE_SHEET_NAMES:
        return "illumina_bridge"
    suffixes = "".join(filepath.suffixes)  # handles .vcf.gz
    if filepath.suffix.lower() in {".csv", ".tsv"}:
        inferred = detect_skill_from_tabular_header(filepath)
        if inferred:
            return inferred
    if suffixes in EXTENSION_MAP:
        return EXTENSION_MAP[suffixes]
    suffix = filepath.suffix.lower()
    return EXTENSION_MAP.get(suffix)


def detect_skill_from_tabular_header(filepath: Path) -> str | None:
    """Detect skill from tabular headers for CSV/TSV input files."""
    try:
        sep = "\t" if filepath.suffix.lower() == ".tsv" else ","
        with open(filepath, "r", encoding="utf-8") as f:
            first_line = f.readline().strip().lower()
            second_line = f.readline().strip().lower()
    except Exception:
        return None

    if not first_line:
        return None

    headers = [h.strip() for h in first_line.split(sep)]
    header_set = set(headers)

    if {"gene", "log2foldchange"} <= header_set and ({"padj", "pvalue"} & header_set):
        return "diff_visualizer"
    if {"cluster", "names", "scores"} <= header_set:
        return "diff_visualizer"
    if {"names", "scores"} <= header_set:
        return "diff_visualizer"

    equity_markers = {"population", "ancestry", "superpopulation", "ethnicity", "country"}
    if header_set & equity_markers:
        return "equity_scorer"

    rnaseq_metadata_markers = {"condition", "batch", "group", "treatment", "donor", "cell_type"}
    if "sample_id" in header_set and (header_set & rnaseq_metadata_markers):
        return "rnaseq_de"

    gene_like = {"gene", "gene_id", "ensembl_id", "symbol"}
    if headers and headers[0] in gene_like and len(headers) >= 4 and second_line:
        values = [value.strip() for value in second_line.split(sep)]
        numeric_count = 0
        for value in values[1:]:
            try:
                float(value)
                numeric_count += 1
            except ValueError:
                continue
        if numeric_count >= 3:
            return "rnaseq_de"

    methylation_markers = {"gender", "sex", "female", "tissue_type", "dataset"}
    if header_set & methylation_markers:
        cg_like = [h for h in headers if h.startswith("cg")]
        if len(cg_like) >= 10:
            return "methylation_clock"

    return None


def detect_skill_from_query(query: str) -> str | None:
    """Determine which skill matches a natural language query."""
    skill, _ = detect_skill_with_hint_from_query(query)
    return skill


def detect_skill_with_hint_from_query(query: str) -> tuple[str | None, str]:
    """Determine which skill matches a natural language query and explain chain-aware routing."""
    query_lower = query.lower()
    has_prs_intent = any(term in query_lower for term in PRS_INTENT_TERMS)
    if has_prs_intent and any(term in query_lower for term in PRS_DTC_TERMS):
        return (
            "gwas_prs",
            "Detected a DTC genotype PRS workflow; use `gwas_prs` for "
            "23andMe/AncestryDNA-style inputs.",
        )
    has_competing_intent = any(term in query_lower for term in PRS_COMPETING_TERMS)
    if "just-prs" in query_lower or (
        has_prs_intent
        and not has_competing_intent
        and any(term in query_lower for term in PRS_VCF_TERMS)
    ):
        return (
            "just_prs_mcp",
            "Detected a VCF/WGS PRS workflow; use the local-stdio `just_prs` bridge.",
        )
    wants_embedding = any(term in query_lower for term in SCRNA_EMBEDDING_TERMS)
    wants_downstream = any(term in query_lower for term in SCRNA_DOWNSTREAM_TERMS)
    has_latent_artifact = any(term in query_lower for term in SCRNA_LATENT_ARTIFACT_TERMS)

    # Chain-aware scRNA routing favors explicit embedding requests unless the
    # user is clearly asking for downstream analysis on an existing latent artifact.
    if has_latent_artifact and wants_downstream:
        return (
            "scrna_orchestrator",
            "Detected a downstream latent-analysis workflow. Use `scrna_orchestrator` "
            "with `--use-rep X_scvi` on `integrated.h5ad` to run clustering, annotation, "
            "and contrastive markers after scVI.",
        )
    if wants_embedding and wants_downstream:
        return (
            "scrna_embedding",
            "Detected a two-step advanced scRNA workflow. First run `scrna_embedding` to "
            "produce `integrated.h5ad`, then run `scrna_orchestrator` with "
            "`--use-rep X_scvi` for downstream clustering, annotation, and contrastive markers.",
        )
    if wants_embedding and has_latent_artifact:
        return (
            "scrna_embedding",
            "Detected an embedding-focused scRNA workflow on an existing latent artifact. "
            "Use `scrna_embedding` to refresh or rebuild the scVI/scANVI latent space "
            "before downstream clustering or annotation.",
        )
    if wants_embedding:
        return (
            "scrna_embedding",
            "Detected an embedding-focused scRNA workflow. Use `scrna_embedding` to "
            "produce `integrated.h5ad` with a scVI/scANVI latent space before "
            "running downstream clustering or annotation.",
        )

    # Prefer longest keyword match to avoid ambiguity (e.g. "variant annotation"
    # should match vcf_annotator, not equity_scorer via "variant" substring)
    best_skill = None
    best_len = 0
    for keyword, skill in KEYWORD_MAP.items():
        if keyword in query_lower and len(keyword) > best_len:
            best_skill = skill
            best_len = len(keyword)
    if best_skill:
        return best_skill, ""
    return None, ""


def detect_routing_hint_for_file(filepath: Path) -> str:
    """Return a routing hint for special-case input files."""
    if filepath.is_dir() and _looks_like_illumina_bundle(filepath):
        return (
            "Detected an Illumina-style export bundle. Use `illumina_bridge` to "
            "normalize SampleSheet, VCF, and QC metrics before downstream analysis."
        )
    if filepath.name == "integrated.h5ad":
        return (
            "Detected `integrated.h5ad`. This is usually the downstream artifact from "
            "`scrna_embedding`; `scrna_orchestrator` can consume it with `--use-rep X_scvi`."
        )
    return ""


def detect_skill_with_flock(query: str) -> tuple[str | None, str]:
    """Use FLock API (open-source LLM) to route ambiguous queries.

    GAP (flagged, not guessed away): ClawBio 1.x resolved this via
    `clawbio.providers.flock.FlockRouter`, where `clawbio` was 1.x's own
    provider-framework package. In 2.0, `clawbio` is the DAG CLI package
    (see pyproject.toml) and has no `providers` submodule, so this import
    always fails here -- there is no 2.0 FLock integration to port. The
    ImportError is caught below exactly as 1.x caught "FLock not
    installed", so `--provider flock` degrades to the same
    "not available" message it would show in 1.x without the optional
    dependency; it does not crash.

    Returns (skill_name, reasoning) or (None, error_message).
    """
    try:
        from clawbio.providers.flock import FlockRouter  # type: ignore[import-not-found]
        router = FlockRouter()
        result = router.route_query_safe(query)
        skill = result.get("skill")
        reasoning = result.get("reasoning", "")
        confidence = result.get("confidence", 0.0)
        if skill and confidence >= 0.5:
            return skill, f"FLock LLM routing (confidence={confidence:.1%}): {reasoning}"
        return None, f"FLock LLM low confidence ({confidence:.1%}): {reasoning}"
    except (ImportError, ValueError) as e:
        return None, f"FLock not available in ClawBio 2.0 (1.x-only integration): {e}"


def sha256_file(filepath: Path) -> str:
    """Compute the SHA-256 checksum of a file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def list_available_skills() -> list[str]:
    """List skill directories under skills/ that contain a SKILL.md.

    This is the 2.0 registry per CLAUDE.md ("skills/ ... This is the
    registry"). It intentionally does NOT include example/ (tutorial/demo
    skills, not registered) or skills not yet ported.
    """
    skills = []
    if not SKILLS_DIR.is_dir():
        return skills
    for d in sorted(SKILLS_DIR.iterdir()):
        if d.is_dir() and (d / "SKILL.md").exists():
            skills.append(d.name)
    return skills


def skill_has_pipeline(skill_name: str) -> bool:
    """True if the skill has a pipeline.yaml (drive it via the clawbio DAG lifecycle)."""
    return (SKILLS_DIR / skill_name / "pipeline.yaml").is_file()


def skill_has_scripts(skill_name: str) -> bool:
    """True if the skill ships runnable Python scripts (top-level or scripts/)."""
    skill_dir = SKILLS_DIR / skill_name
    if not skill_dir.is_dir():
        return False
    py_files = [f for f in skill_dir.glob("*.py") if f.is_file()]
    scripts_dir = skill_dir / "scripts"
    if scripts_dir.is_dir():
        py_files += [f for f in scripts_dir.glob("*.py") if f.is_file()]
    return any(f.name != "__init__.py" for f in py_files)


def skill_kind(skill_name: str) -> str:
    """Classify a skill's runtime shape for routing advice.

    - "pipeline"  -- has pipeline.yaml; drive via clawbio start/next/open/done/bundle.
    - "script"    -- no pipeline.yaml but ships .py scripts; run per its SKILL.md,
                      no clawbio DAG lifecycle applies (2.0's pipeline.yaml is optional).
    - "stub"      -- SKILL.md only; apply the methodology manually, nothing to execute.
    - "unported"  -- no skills/<name>/SKILL.md at all (most 1.x routing targets,
                      as of this port -- see SKILL.md for what's actually ported).
    """
    skill_dir = SKILLS_DIR / skill_name
    if not skill_dir.is_dir() or not (skill_dir / "SKILL.md").is_file():
        return "unported"
    if skill_has_pipeline(skill_name):
        return "pipeline"
    if skill_has_scripts(skill_name):
        return "script"
    return "stub"


def recommend_invocation(skill_name: str, inputs: dict[str, str] | None = None) -> str:
    """Return the command an agent should run next for a routed skill.

    Bio Orchestrator only recommends -- it never invokes `clawbio` or a
    skill's scripts itself (CLAUDE.md: "the CLI orchestrates, the agent
    executes, neither improvises"). This replaces 1.x's `route_to_clawbio()` /
    `SKILL_REGISTRY_MAP`, which called a `run_skill()` helper in a top-level
    `clawbio.py` runner that has no 2.0 equivalent.
    """
    kind = skill_kind(skill_name)
    if kind == "unported":
        return (
            f"# '{skill_name}' has no skills/{skill_name}/SKILL.md -- not yet ported to "
            f"ClawBio 2.0. See the ClawBio 1.x skill of the same name (kebab-case) for its "
            f"pre-2.0 methodology in the meantime."
        )
    if kind == "pipeline":
        flags = " ".join(f"--input {k}={v}" for k, v in (inputs or {}).items())
        flags = flags or "--input <name>=<value> ..."
        return (
            f"clawbio start skills/{skill_name} {flags}\n"
            "# then loop: clawbio next -> clawbio open <step> -> "
            "clawbio done <step> --output <emit>=<path> -> ... -> clawbio bundle\n"
            "# see ../../USAGE.md for the full lifecycle and refusals"
        )
    if kind == "script":
        return (
            f"# skills/{skill_name} has no pipeline.yaml (optional in 2.0); "
            f"follow its SKILL.md directly to run its scripts. No clawbio DAG lifecycle applies."
        )
    return f"# skills/{skill_name} is a SKILL.md-only stub; apply its methodology manually."


def generate_report_header(
    title: str,
    skills_used: list[str],
    input_files: list[Path],
) -> str:
    """Generate the standard report header in markdown."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    checksums = []
    for f in input_files:
        if f.exists():
            checksums.append(f"- `{f.name}`: `{sha256_file(f)}`")
        else:
            checksums.append(f"- `{f.name}`: (file not found)")

    return f"""# Analysis Report: {title}

**Date**: {now}
**Skills used**: {', '.join(skills_used)}
**Input files**:
{chr(10).join(checksums)}

---
"""


def append_audit_log(output_dir: Path, action: str, details: str = "") -> None:
    """Append an entry to the audit log."""
    log_file = output_dir / "analysis_log.md"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    entry = f"- **{now}**: {action}"
    if details:
        entry += f" -- {details}"
    entry += "\n"

    is_new = not log_file.exists() or log_file.stat().st_size == 0
    with open(log_file, "a") as f:
        if is_new:
            f.write("# Analysis Audit Log\n\n")
        f.write(entry)


def write_result_json(output_dir: Path, skill: str, version: str, summary: dict, data: dict) -> None:
    """Write result.json for the routing decision.

    1.x delegated this to a shared `clawbio.common.report.write_result_json`
    library that has no 2.0 counterpart (2.0 tracks reproducibility via
    `.clawbio-run/state.json` + `clawbio bundle`, not a per-skill shared
    report library) -- reimplemented locally rather than assuming one exists.
    """
    payload = {
        "skill": skill,
        "version": version,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "summary": summary,
        "data": data,
    }
    (output_dir / "result.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def detect_multiple_skills(query: str) -> list[str]:
    """Detect all matching skills from a query (not just the first one).

    Returns a list of skill-directory-slug names (may include unported skills;
    callers should check `skill_kind()` before assuming skills/<name> exists).
    """
    skill, _ = detect_skill_with_hint_from_query(query)
    if skill in {"scrna_embedding", "scrna_orchestrator"}:
        return [skill]

    query_lower = query.lower()
    matched = []
    seen = set()
    for keyword, skill in KEYWORD_MAP.items():
        if keyword in query_lower and skill not in seen:
            matched.append(skill)
            seen.add(skill)
    return matched


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Bio Orchestrator: route bioinformatics requests to ClawBio 2.0 skills. "
            "Advisory only -- prints the routing decision and the command to run next; "
            "never invokes `clawbio` or a skill itself."
        )
    )
    parser.add_argument("--input", "-i", help="Input file path or natural language query")
    parser.add_argument("--skill", "-s", help="Force a specific skill (bypasses auto-detection)")
    parser.add_argument("--skills", help="Comma-separated list of skills to plan for (multi-skill mode)")
    parser.add_argument(
        "--profile", "-p",
        help="Path to patient profile JSON (carried through into result.json; "
             "1.x's profile-aware dispatch logic lived in the dropped run_skill() path)",
    )
    parser.add_argument("--output", "-o", default=".", help="Output directory for result.json / analysis_log.md")
    parser.add_argument("--list-skills", action="store_true", help="List skills registered under skills/")
    parser.add_argument("--multi", action="store_true", help="Detect and plan for all matching skills, not just the first")
    parser.add_argument(
        "--provider", choices=["keyword", "flock"], default="keyword",
        help="Routing strategy: 'keyword' (default, rule-based) or 'flock' "
             "(1.x-only LLM router; always reports unavailable in 2.0, see detect_skill_with_flock)",
    )
    args = parser.parse_args()

    if args.list_skills:
        skills = list_available_skills()
        print("Skills registered under skills/:")
        for s in skills:
            print(f"  - {s}")
        return

    # Multi-skill mode: explicit skill list -> print a plan, don't execute.
    if args.skills:
        skill_list = [s.strip() for s in args.skills.split(",") if s.strip()]
        print(f"Plan: {skill_list}")
        plan = {}
        for s in skill_list:
            invocation = recommend_invocation(s)
            plan[s] = invocation
            print(f"\n# {s} ({skill_kind(s)})\n{invocation}")

        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)
        append_audit_log(output_dir, f"Planned multi-skill: {skill_list}", f"input={args.input}")
        write_result_json(
            output_dir=output_dir,
            skill="bio_orchestrator",
            version="0.2.0",
            summary={"skills_planned": skill_list},
            data={"plan": plan},
        )
        return

    if not args.input and not args.profile:
        parser.print_help()
        sys.exit(1)

    # Single-skill detection
    input_path = Path(args.input) if args.input else None
    routing_hint = ""

    if args.skill:
        # SEC INT-002: reject path traversal in skill name
        if "/" in args.skill or "\\" in args.skill or ".." in args.skill:
            print(f"Invalid skill name: {args.skill}")
            sys.exit(1)
        skill = args.skill
        method = "user-specified"
    elif input_path and input_path.exists():
        skill = detect_skill_from_file(input_path)
        method = "file-extension"
        routing_hint = detect_routing_hint_for_file(input_path)
    elif args.input:
        # Multi-detect mode: find all matching skills, print a plan for each.
        if args.multi:
            skills = detect_multiple_skills(args.input)
            if skills:
                print(f"Detected {len(skills)} skills: {skills}")
                plan = {}
                for s in skills:
                    invocation = recommend_invocation(s)
                    plan[s] = invocation
                    print(f"\n# {s} ({skill_kind(s)})\n{invocation}")
                output_dir = Path(args.output)
                output_dir.mkdir(parents=True, exist_ok=True)
                write_result_json(
                    output_dir=output_dir,
                    skill="bio_orchestrator",
                    version="0.2.0",
                    summary={"skills_planned": skills},
                    data={"plan": plan},
                )
                return
        skill, routing_hint = detect_skill_with_hint_from_query(args.input)
        method = "keyword"
    else:
        skill = None
        method = "none"

    # Fallback: if keyword matching failed, try FLock LLM routing (see
    # detect_skill_with_flock docstring -- this always reports unavailable
    # in 2.0, it is not a crash path).
    if not skill and args.provider == "flock" and args.input:
        print("Keyword matching failed. Trying FLock LLM routing...")
        skill, reasoning = detect_skill_with_flock(args.input)
        method = "flock-llm"
        if skill:
            print(f"FLock routed to: {skill} -- {reasoning}")
        else:
            print(f"FLock routing: {reasoning}")

    if not skill:
        print(f"Could not determine skill for input: {args.input}")
        print("Skills registered under skills/:", ", ".join(list_available_skills()) or "(none)")
        no_match_result = {
            "input": args.input,
            "detected_skill": None,
            "detection_method": method,
            "confidence": 0.0,
            "available_skills": list_available_skills(),
        }
        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)
        write_result_json(
            output_dir=output_dir,
            skill="bio_orchestrator",
            version="0.2.0",
            summary={"detected_skill": None, "method": method},
            data=no_match_result,
        )
        print(json.dumps(no_match_result, indent=2))
        sys.exit(1)

    kind = skill_kind(skill)
    if kind == "unported":
        print(
            f"NOTE: '{skill}' is not yet ported to ClawBio 2.0 (no skills/{skill}/SKILL.md). "
            f"Apply the ClawBio 1.x skill's methodology manually until it's ported.",
            file=sys.stderr,
        )
    elif kind == "stub":
        print(
            f"WARNING: '{skill}' is a SKILL.md-only stub (no pipeline.yaml, no scripts). "
            f"The agent can apply the methodology from its SKILL.md but there is nothing to execute.",
            file=sys.stderr,
        )

    invocation = recommend_invocation(skill)

    # Output routing decision
    result = {
        "input": args.input,
        "detected_skill": skill,
        "skill_kind": kind,
        "detection_method": method,
        "recommended_invocation": invocation,
        "available_skills": list_available_skills(),
    }
    if routing_hint:
        result["routing_hint"] = routing_hint
    if args.profile:
        result["profile"] = args.profile
    print(json.dumps(result, indent=2))

    # Log the routing
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    append_audit_log(output_dir, f"Routed to {skill}", f"input={args.input}, method={method}, kind={kind}")

    write_result_json(
        output_dir=output_dir,
        skill="bio_orchestrator",
        version="0.2.0",
        summary={"detected_skill": skill, "method": method, "kind": kind},
        data=result,
    )


if __name__ == "__main__":
    main()
