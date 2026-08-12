"""Validate pipeline.schema.json against the real demo skills.

This pins the schema to actual usage: any change that breaks variant_annotation
or gwas_lookup is caught here. Cross-step semantics (cycles, unresolved
placeholders, etc.) live in the python validator and are tested separately in
test_pipeline_load.py — JSON Schema only covers shape.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

jsonschema = pytest.importorskip("jsonschema")

from tests.conftest import (
    ANALYZE_FASTA,
    BIGQUERY_PUBLIC,
    BIOCONDUCTOR_BRIDGE,
    CLAW_ANCESTRY_PCA,
    CLAW_METAGENOMICS,
    CLINPGX,
    CRISPR_SCREEN_TRIAGE,
    DIFF_VISUALIZER,
    EQUITY_SCORER,
    GALAXY_BRIDGE,
    GENOME_COMPARE,
    GWAS_LOOKUP,
    GWAS_PRS,
    MARKER_DOMINANCE_MAPPER,
    NFCORE_RNASEQ_WRAPPER,
    NFCORE_SAREK_WRAPPER,
    NFCORE_SCRNASEQ_WRAPPER,
    NUTRIGX,
    PHARMGX_REPORTER,
    PHYLOGENETICS_BUILDER,
    PROFILE_REPORT,
    REPO_ROOT,
    RNASEQ_DE,
    SAMPLE_QC_TRIAGE,
    SCRNA_EMBEDDING,
    SCRNA_ORCHESTRATOR,
    UKB_NAVIGATOR,
    VARIANT_ANNOTATION,
)

SCHEMA_PATH = REPO_ROOT / "pipeline.schema.json"


@pytest.fixture(scope="module")
def validator():
    schema = json.loads(SCHEMA_PATH.read_text())
    jsonschema.Draft7Validator.check_schema(schema)
    return jsonschema.Draft7Validator(schema)


@pytest.mark.parametrize(
    "skill_dir",
    [
        VARIANT_ANNOTATION,
        GWAS_LOOKUP,
        ANALYZE_FASTA,
        RNASEQ_DE,
        CLAW_ANCESTRY_PCA,
        BIGQUERY_PUBLIC,
        CLAW_METAGENOMICS,
        CLINPGX,
        CRISPR_SCREEN_TRIAGE,
        DIFF_VISUALIZER,
        EQUITY_SCORER,
        GENOME_COMPARE,
        GWAS_PRS,
        MARKER_DOMINANCE_MAPPER,
        NUTRIGX,
        PHARMGX_REPORTER,
        PHYLOGENETICS_BUILDER,
        PROFILE_REPORT,
        SAMPLE_QC_TRIAGE,
        UKB_NAVIGATOR,
        SCRNA_EMBEDDING,
        SCRNA_ORCHESTRATOR,
        BIOCONDUCTOR_BRIDGE,
        GALAXY_BRIDGE,
        NFCORE_RNASEQ_WRAPPER,
        NFCORE_SAREK_WRAPPER,
        NFCORE_SCRNASEQ_WRAPPER,
    ],
)
def test_real_skills_pass_json_schema(validator, skill_dir: Path):
    data = yaml.safe_load((skill_dir / "pipeline.yaml").read_text())
    errors = list(validator.iter_errors(data))
    assert not errors, "\n".join(f"{list(e.absolute_path)}: {e.message}" for e in errors)


def test_schema_rejects_missing_required_top_level(validator):
    bad = {"skill": "x", "version": 1}  # no steps
    assert list(validator.iter_errors(bad))


def test_schema_rejects_wrong_version(validator):
    bad = {"skill": "x", "version": 2, "steps": [{"id": "a", "summary": "s", "command_template": "echo"}]}
    errors = list(validator.iter_errors(bad))
    assert any("version" in str(e.absolute_path) or "const" in e.message for e in errors)


def test_schema_rejects_empty_steps(validator):
    bad = {"skill": "x", "version": 1, "steps": []}
    assert list(validator.iter_errors(bad))


def test_schema_rejects_step_missing_required(validator):
    bad = {"skill": "x", "version": 1, "steps": [{"id": "a", "summary": "s"}]}  # no command_template
    assert list(validator.iter_errors(bad))


def test_schema_rejects_unknown_step_field(validator):
    bad = {
        "skill": "x", "version": 1,
        "steps": [{"id": "a", "summary": "s", "command_template": "echo", "when": "always"}],
    }
    assert list(validator.iter_errors(bad))


def test_schema_rejects_bad_id_format(validator):
    bad = {
        "skill": "x", "version": 1,
        "steps": [{"id": "1-bad", "summary": "s", "command_template": "echo"}],
    }
    assert list(validator.iter_errors(bad))
