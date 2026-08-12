"""Shared fixtures for clawbio tests.

Tests do NOT mock the filesystem or state.json — they run the real commands
against the real demo skill in a per-test tmp directory. 1.x got burned by
mock/prod divergence; 2.0 keeps it real.
"""
from __future__ import annotations

from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
VARIANT_ANNOTATION = REPO_ROOT / "example" / "variant_annotation"
GWAS_LOOKUP = REPO_ROOT / "skills" / "gwas_lookup"
ANALYZE_FASTA = REPO_ROOT / "skills" / "analyze_fasta"
RNASEQ_DE = REPO_ROOT / "skills" / "rnaseq_de"
CLAW_ANCESTRY_PCA = REPO_ROOT / "skills" / "claw_ancestry_pca"
BIGQUERY_PUBLIC = REPO_ROOT / "skills" / "bigquery_public"
CLAW_METAGENOMICS = REPO_ROOT / "skills" / "claw_metagenomics"
CLINPGX = REPO_ROOT / "skills" / "clinpgx"
CRISPR_SCREEN_TRIAGE = REPO_ROOT / "skills" / "crispr_screen_triage"
DIFF_VISUALIZER = REPO_ROOT / "skills" / "diff_visualizer"
EQUITY_SCORER = REPO_ROOT / "skills" / "equity_scorer"
GENOME_COMPARE = REPO_ROOT / "skills" / "genome_compare"
GWAS_PRS = REPO_ROOT / "skills" / "gwas_prs"
MARKER_DOMINANCE_MAPPER = REPO_ROOT / "skills" / "marker_dominance_mapper"
NUTRIGX = REPO_ROOT / "skills" / "nutrigx"
PHARMGX_REPORTER = REPO_ROOT / "skills" / "pharmgx_reporter"
PHYLOGENETICS_BUILDER = REPO_ROOT / "skills" / "phylogenetics_builder"
PROFILE_REPORT = REPO_ROOT / "skills" / "profile_report"
SAMPLE_QC_TRIAGE = REPO_ROOT / "skills" / "sample_qc_triage"
UKB_NAVIGATOR = REPO_ROOT / "skills" / "ukb_navigator"
SCRNA_EMBEDDING = REPO_ROOT / "skills" / "scrna_embedding"
SCRNA_ORCHESTRATOR = REPO_ROOT / "skills" / "scrna_orchestrator"
BIOCONDUCTOR_BRIDGE = REPO_ROOT / "skills" / "bioconductor_bridge"
GALAXY_BRIDGE = REPO_ROOT / "skills" / "galaxy_bridge"
NFCORE_RNASEQ_WRAPPER = REPO_ROOT / "skills" / "nfcore_rnaseq_wrapper"
NFCORE_SAREK_WRAPPER = REPO_ROOT / "skills" / "nfcore_sarek_wrapper"
NFCORE_SCRNASEQ_WRAPPER = REPO_ROOT / "skills" / "nfcore_scrnaseq_wrapper"


@pytest.fixture
def run_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Chdir into a fresh tmp dir so each test gets its own .clawbio-run/."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def variant_inputs(run_cwd: Path) -> dict[str, str]:
    """Create the two input files variant_annotation needs and return paths."""
    vcf = run_cwd / "input.vcf"
    vcf.write_text("##fileformat=VCFv4.2\n")
    ref = run_cwd / "ref.fa"
    ref.write_text(">chr1\nACGT\n")
    return {"vcf_path": str(vcf), "reference": str(ref)}
