---
name: claw_semantic_sim
description: Semantic Similarity Index for disease research literature using PubMedBERT embeddings
license: MIT
metadata:
  version: 0.1.0
  author: Manuel Corpas
  tags:
  - health-equity
  - semantic-analysis
  - NLP
  - PubMedBERT
  - disease-neglect
  openclaw:
    requires:
      bins:
      - python3
    always: false
    emoji: 🔬
    homepage: https://github.com/ClawBio/ClawBio
    os:
    - darwin
    - linux
    install:
    - kind: pip
      package: torch
    - kind: pip
      package: transformers
    - kind: pip
      package: h5py
    - kind: pip
      package: umap-learn
    - kind: pip
      package: biopython
    - kind: pip
      package: networkx
    trigger_keywords:
    - semantic similarity
    - disease neglect
    - research gaps
    - NTDs
    - SII
    - knowledge silo
---

# 🦖 Semantic Similarity Index

Measure how isolated or connected disease research is across the global biomedical literature, using PubMedBERT embeddings on PubMed abstracts spanning 175 GBD diseases.

Port of ClawBio 1.x [`claw-semantic-sim`](https://github.com/ClawBio/ClawBio/tree/main/skills/claw-semantic-sim).

Driver: [USAGE.md](../../USAGE.md) for CLI lifecycle — but see "Port status" below: this skill has **no `pipeline.yaml`**, so there is no `clawbio` lifecycle to drive for it yet.

## What it does

1. Takes a disease list (GBD taxonomy) as input
2. Retrieves PubMed abstracts (2000-2025) for each disease with quality filtering
3. Generates 768-dimensional PubMedBERT embeddings for every abstract
4. Computes four semantic equity metrics per disease:
   - **Semantic Isolation Index (SII)**: average cosine distance to k-nearest disease neighbours; higher = more isolated, less connected research
   - **Knowledge Transfer Potential (KTP)**: cross-disease centroid similarity; higher = more potential for research spillover
   - **Research Clustering Coefficient (RCC)**: within-disease embedding variance; higher = more diverse research approaches
   - **Temporal Semantic Drift**: cosine distance between yearly centroids; measures how research focus evolves
5. Generates publication-quality multi-panel figures:
   - **Panel A**: Semantic isolation by disease category (boxplot)
   - **Panel B**: Top 20 most semantically isolated diseases (bar chart, NTD/Global South colour-coded)
   - **Panel C**: Semantic isolation vs research volume (scatter with regression)
   - **Panel D**: NTD vs non-NTD significance test (Welch's t-test, Cohen's d)
6. Produces a markdown report with all metrics, rankings, and reproducibility bundle

## Why this exists

If you ask ChatGPT to "measure research neglect for diseases," it will:
- Not know which embedding model to use for biomedical text
- Hallucinate metrics that sound plausible but have no methodological grounding
- Skip quality filtering (year coverage, abstract coverage, minimum papers)
- Not handle MPS acceleration or checkpointed batch processing
- Produce a single scatter plot with no disease classification

This skill encodes the correct methodological decisions:
- Uses PubMedBERT (the gold-standard biomedical language model)
- Fetches from PubMed with exponential backoff and NCBI rate limiting
- Quality filters: year coverage >= 70%, abstract coverage >= 95%, minimum 50 papers
- Batch embedding with Apple MPS acceleration and CPU fallback
- Checkpointed processing (resume after interruption)
- HDF5 storage with gzip compression and SHA-256 checksums
- Classification against WHO NTD list and Global South priority diseases
- Statistical significance testing (Welch's t-test, Cohen's d)

## Key Finding

Neglected tropical diseases (NTDs) are significantly more semantically isolated than other conditions (P < 0.001, Cohen's d = 0.8+). They exist in knowledge silos with limited cross-disciplinary research bridges. The 25 most isolated diseases are disproportionately Global South priority conditions.

## Pipeline (as described in ClawBio 1.x — not implemented; see "Port status" below)

```
05-00-heim-sem-setup.py     # Validate environment, create directories
05-01-heim-sem-fetch.py     # Retrieve PubMed abstracts (checkpointed)
05-02-heim-sem-embed.py     # Generate PubMedBERT embeddings (MPS/CPU)
05-03-heim-sem-compute.py   # Compute SII, KTP, RCC, temporal drift
05-04-heim-sem-figures.py   # Generate publication figures
05-05-heim-sem-integrate.py # Merge with biobank + clinical trial dimensions
```

### Demo (as described in ClawBio 1.x — script does not exist; see "Port status" below)

```bash
python semantic_sim.py --demo --output demo_report
```

The demo was described as using pre-computed embeddings and metrics for 175 GBD diseases to generate the full 4-panel figure instantly. No `semantic_sim.py` or precomputed embeddings ship in the 1.x source — see below.

## Example Output (as described in ClawBio 1.x, illustrative only — no script produces this)

```
Semantic Similarity Index
=========================
Diseases analysed: 175
Total PubMed abstracts: 13,100,000
Embedding model: PubMedBERT (768-dim)

Metric Ranges:
  SII: 0.0412 - 0.1893
  KTP: 0.6234 - 0.9187
  RCC: 0.0891 - 0.3421

Key Finding:
  NTDs show +38% higher semantic isolation
  P < 0.0001, Cohen's d = 0.84
  14/25 most isolated diseases are Global South priority

Figures saved to: demo_report/
  Fig5_Semantic_Structure.png (300 dpi)
  Fig5_Semantic_Structure.pdf (vector)

Reproducibility:
  commands.sh | environment.yml | checksums.sha256
```

## Interpretation Guide

- **High SII**: Disease research exists in a knowledge silo; limited cross-disciplinary bridges
- **Low KTP**: Research on this disease has few methodological overlaps with others
- **High RCC**: Diverse research approaches within the disease (many subtopics)
- **High Temporal Drift**: Research focus has shifted significantly over time
- NTDs shown in **red**, Global South diseases in **orange**, others in **grey**
- The scatter plot (Panel C) reveals the inverse relationship between research volume and isolation

## Citation

If you use this skill in a publication, please cite:

- Corpas, M. et al. (2026). HEIM: Health Equity Index for Measuring structural bias in biomedical research. Under review.
- Corpas, M. (2026). ClawBio. https://github.com/ClawBio/ClawBio

## Port status: no pipeline.yaml (unimplemented in 1.x)

**This skill ships `SKILL.md` only. There is no `pipeline.yaml`, no `scripts/`, and no `environment.yml`, and none should be added until real code exists to back them.**

The ClawBio 1.x source directory (`ClawBio/skills/claw-semantic-sim/`) contains exactly one file: `SKILL.md`. There is no `05-00-heim-sem-setup.py` through `05-05-heim-sem-integrate.py`, no `semantic_sim.py`, no precomputed demo embeddings, no data files — none of the six pipeline scripts or the demo entrypoint named in the prose above actually exist in the 1.x source. The entire "Pipeline" and "Demo" sections quoted above are aspirational documentation for an LLM to improvise against at runtime, not a description of shipped code. This is why those sections above are explicitly marked "as described in ClawBio 1.x — not implemented."

ClawBio 2.0's core contract (see `CLAUDE.md`) is that **the LLM orchestrates but does not improvise**: every `pipeline.yaml` step is a `command_template` invoking a real, deterministic, reproducible command. Writing a `pipeline.yaml` for this skill would require first writing the six scripts it references — a from-scratch PubMedBERT embedding pipeline over a multi-million-abstract PubMed corpus — which is a substantial new science/ML implementation project, not a port of existing code. That is explicitly out of scope for a 1.x→2.0 port (per this task's instructions) and would violate "no improvisation" in the opposite direction: fabricating a *deterministic-looking* pipeline around code that was never real would be worse than leaving the gap visible.

Per `CLAUDE.md`'s "`pipeline.yaml` is optional in 2.0" migration path, and following the precedent set by [`skills/bio_orchestrator/SKILL.md`](../bio_orchestrator/SKILL.md) (a skill also ported as `SKILL.md`-only, for a different reason — it's a routing meta-agent with no fixed DAG shape), this port stops at documentation. Unlike `bio_orchestrator`, this isn't a shape mismatch — it's a missing implementation. If an agent is asked to run this skill's analysis today, it should say so plainly rather than attempting to improvise the pipeline described above.

### What a real implementation would need

To port this skill properly (and only then add a `pipeline.yaml`), someone would need to build, from scratch:

1. **A PubMed abstract corpus for 175 GBD diseases.** A retrieval step against NCBI E-utilities (or a bulk PubMed baseline/updatefiles ingest) covering 2000–2025, per-disease, with the quality filters named in the prose: year coverage ≥ 70%, abstract coverage ≥ 95%, minimum 50 papers per disease. Needs exponential backoff and NCBI rate-limit handling to be reproducible at ~13M-abstract scale.
2. **A PubMedBERT embedding step.** Batch inference with `microsoft/BiomedNLP-PubMedBERT-*` (or equivalent) over every retrieved abstract, producing 768-dimensional embeddings, with Apple MPS acceleration and CPU fallback, and checkpointed/resumable batch processing (interruption-safe for a multi-day run).
3. **Deterministic storage.** HDF5 (`h5py`) storage of the embedding matrix with gzip compression and per-shard SHA-256 checksums, so `clawbio bundle`-style reproducibility is actually meaningful for the embedding artifact itself, not just the driver script.
4. **The four metric computations**, defined precisely enough to be a `command_template` rather than an LLM improvisation each run:
   - Semantic Isolation Index (SII): mean cosine distance to k-nearest neighbour diseases in embedding space (k needs to be fixed and documented).
   - Knowledge Transfer Potential (KTP): cross-disease centroid cosine similarity.
   - Research Clustering Coefficient (RCC): within-disease embedding variance.
   - Temporal Semantic Drift: cosine distance between consecutive yearly centroids.
5. **Classification data**: a WHO NTD list and a Global South priority-disease list, versioned and bundled as `data/` fixtures (the way `skills/gwas_lookup/data/demo_rs3798220.json` bundles a fixture), so the NTD/Global South color-coding and the Welch's t-test / Cohen's d significance test in Panel D are reproducible against a pinned classification, not looked up ad hoc.
6. **A figure-generation step** (`umap-learn`, matplotlib or similar) producing the deterministic 4-panel figure at 300 dpi PNG + vector PDF.

Only once scripts implementing the above exist under `skills/claw_semantic_sim/scripts/` should a `pipeline.yaml` be written wrapping them as `command_template` steps (setup → fetch → embed → compute → figures → integrate, mirroring the six-script shape named in the 1.x prose above) — mechanically similar in spirit to how [`skills/gwas_lookup/pipeline.yaml`](../gwas_lookup/pipeline.yaml) wraps its 11 real fetch/merge/report scripts.
