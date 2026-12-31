---
title: Process Landscape
purpose: Survey of chunking, table/figure extraction, NER, RAG indexing, schema-templated extraction, and CanonicalDoc normalization for the process stage
created: 2026-04-26
updated: 2026-12-31
validated_links: 2026-10-09
category: landscape
---

Survey of candidates for the **process** stage — chunking, supplemental table/figure extraction, NER, RAG indexing, and normalization to `CanonicalDoc` (`ExtractionBundle → CanonicalDoc`, [roadmap §0.5.0](../roadmap.md#050--domain-packs)). Companion files: [ingest.md](ingest.md), [output.md](output.md), [e2e-systems.md](e2e-systems.md), [domain-extraction.md](domain-extraction.md).

Rows carry a trailing `*(added YYYY-MM-DD)*` or `*(verified YYYY-MM-DD)*` marker recording when that row's version, star-count, and licence facts were last checked against first-party sources. The frontmatter date covers the file; these cover the individual row. A row with no marker predates the convention and should be treated as unverified since the frontmatter `updated` date.

`CanonicalDoc` fields: `version`, `source_sha256`, `built_at`, `input_format`, `root` (normalized tree), `tier_summary` (Quick vs Comprehensive — see [architecture.md](../architecture.md)). "Canonical" means a normalized tree rooted at `root` carrying tier-aware summary.

## Selection criteria

1. **License compatibility** — Apache-2.0 / MIT preferred; AGPL/GPL opt-in only.
2. **Runtime footprint** — Python-native preferred; model downloads and GPU requirements declared.
3. **Data-locality fit** — local-only vs cloud-required; critical for [§0.5.0](../roadmap.md#050--domain-packs) policy enforcement.
4. **Format coverage / domain fit** — chunkers, NER models.
5. **Maintenance signal** — active releases, non-trivial user base.

## 1. Chunking strategies

| Tool | Strategy | License | Runtime | Locality | Verdict |
| --- | --- | --- | --- | --- | --- |
| **langchain-text-splitters** | Fixed-size, recursive, Markdown/HTML-aware | MIT | Python, CPU | local | **Primary** — zero-model splits; `MarkdownHeaderTextSplitter` maps onto `CanonicalDoc.root` heading tree. Slim sub-package avoids full LangChain footprint. |
| **llama-index-core** node parsers | Semantic, layout-aware, sentence-window, hierarchical | MIT | Python; some pull sentence-transformers (GPU optional) | local | **Candidate** — `HierarchicalNodeParser` mirrors tier hierarchy; evaluate footprint. |
| **semantic-chunker** | Embedding-similarity boundary detection | MIT | Python + sentence-transformers (~300 MB) | local | **Optional (Comprehensive)** — improves coherence; gate behind `[semantic]` extra. |
| **unstructured** chunking | Layout/title-aware, element-boundary | Apache-2.0 | Python; optional native deps | local | **Transitive** — only when unstructured produced the elements. |
| **adaptive-chunking** (`ekimetrics/adaptive-chunking`) | Per-document method selection via 5 intrinsic quality metrics (size compliance, intrachunk cohesion, contextual coherence, block integrity, missing-reference error); ships 4 default splitters (recursive ×2, page, LLM-regex); pluggable | MIT (core); `[coref]` extra is CC-BY-NC-SA-4.0, `[parsing]` extra is AGPL-3.0 | Python + spaCy; Docling default parser; optional Jina embeddings | local (core) | **Candidate (Comprehensive)** — LREC 2026 paper (arXiv 2603.25333); 67.7 retrieval completeness vs 58.1 langchain-recursive on 33-doc CLAIR corpus (Wilcoxon p < 0.05). Core MIT is drop-in; gate `[coref]` and `[parsing]` extras. Metrics layer doubles as ground-truth-free chunk eval — cross-ref for [§0.6.0 eval](../roadmap.md#060--eval). |
| **chonkie** ([repo](https://github.com/chonkie-inc/chonkie)) | Chunking library with late-chunking support; token-aware, semantic, and late-interaction modes | MIT | Python + sentence-transformers (optional) | local | **Candidate** — v1.7.0 (2026-07-07), 4.7k stars. Late-chunking (ColBERT-style) improves dense retrieval for long documents. Gate behind `[semantic]` extra; evaluate against semantic-chunker at §0.4.0. *(verified 2026-08-09)* |
| **custom layout-aware** | Tier-split over `CanonicalDoc.root` | n/a (our code) | Python, CPU | local | **Primary** — first-class path; the canonical tree already encodes hierarchy. |

**Notes** — For Quick tier, walking the heading tree replaces external chunkers. External chunkers matter for the Comprehensive RAG-index path. `adaptive-chunking` is the academic-validated picker on top of the rest; its 5 intrinsic metrics are reusable independently of which splitter wins per doc.

## 2. Table / figure extraction (supplemental)

When extraction backends (docling, Kreuzberg) miss or mangle tables/figures.

| Tool | Role | License | Runtime | Locality | Verdict |
| --- | --- | --- | --- | --- | --- |
| **pdfplumber** | Text + tables + bbox from PDFs | MIT | Python + pdfminer.six | local | **Primary (light fallback)** — no native deps beyond pdfminer; lower recall than Camelot but easy default. |
| **Camelot** ([repo](https://github.com/camelot-dev/camelot)) | Lattice + stream table extraction from PDFs | MIT | Python + Ghostscript + OpenCV | local | **Optional** — best lattice recall on born-digital PDFs; Ghostscript native dep. **v2.0.0 stable (2026-06-04)** — migrated the backend to playa-pdf and added optional neural-ML flavor support; active fork at `camelot-dev/camelot` (~3.8k stars). The `atlanhq/camelot-py` fork (NOASSERTION licence, dormant 2023-01-05) is a dead end — do not use. Pin to `camelot-dev/camelot` only. *(verified 2026-08-09)* |
| **img2table** | Heuristic table extraction from images and PDFs | Apache-2.0 | Python + OpenCV | local | **Optional** — CPU-only fallback for image/scan paths without GPU. |
| **table-transformer (TATR)** ([repo](https://github.com/microsoft/table-transformer)) | DETR-based table detection + structure recognition | MIT | Python + torch (~1–2 GB) | local (GPU preferred) | **Optional (Comprehensive)** — Microsoft TATR; gate behind `[table-gpu]`. Last release v1.0.0 (2023); Microsoft repo dormant (community PRs open into 2026, none merged); HuggingFace weights stable. Do not expect upstream fixes — see **gmft** below for an actively-maintained packaging of the same model. *(verified 2026-08-09)* |
| **marker** ([repo](https://github.com/datalab-to/marker)) | Layout-aware PDF → Markdown with table/figure extraction; hard-deps **surya** ([repo](https://github.com/datalab-to/surya)) for layout detection | **Apache-2.0** (code, since v2.0.0); bundled weights remain **modified OpenRAIL-M** (Tier G — see [domain-extraction.md license tier reference](domain-extraction.md#license-tier-reference)) | Python + torch; GPU preferred (v2.0.0 adds CPU support) | PDF, images | **Optional (weights gate only)** — marker v2.0.0 (2026-07-20), 38.6k stars; surya code remains Apache-2.0. The "Marker 2" rewrite relicensed marker's own code GPL-3.0 → Apache-2.0, lifting the code-level gate. Bundled weights (marker + surya) stay Tier-G OpenRAIL-M (free below USD 5M revenue *or* funding) — gate the weight download behind `[marker]`, not the package import. *(licence change verified 2026-08-09)* |
| **gmft** ([repo](https://github.com/conjuncts/gmft)) | Lightweight wrapper around Microsoft's Table Transformer (TATR) + pypdfium2 for fast table extraction; PyMuPDF integration isolated into a separate `gmft_pymupdf` package to keep the core AGPL-free | MIT | Python + torch (TATR) + pypdfium2; no detectron2/poppler/paddleocr/tesseract | local | **Optional (TATR packaging, lighter deps)** — v0.4.4 (2026-07-24), 541 stars, active. Directly addresses the dormancy caveat on the raw table-transformer row: same model, actively maintained, licence-clean, and dependency-light. Prefer this over wiring TATR directly. *(added 2026-08-09)* |

**Notes** — Priority: pdfplumber as default → Camelot for lattice precision → img2table for CPU image paths → gmft (or raw table-transformer) for full Comprehensive accuracy → marker/surya last (code now Apache-2.0; **weights** still opt-in-only). None overlap with docling/Kreuzberg's primary role; they are remediation layers.

## 3. Entity extraction / NER

| Tool | Approach | License | Runtime | Locality | Verdict |
| --- | --- | --- | --- | --- | --- |
| **spaCy** | Rule + statistical NER, 50+ language models | MIT | Python; models 12–560 MB | local | **Primary** — deterministic, fast, no GPU for `en_core_web_sm/md`. |
| **GLiNER** ([repo](https://github.com/urchade/GLiNER)) | Generative LM-based zero-shot NER | Apache-2.0 | Python + torch (~500 MB) | local | **Candidate (Comprehensive)** — v0.2.28 (2026-07-24), 3.5k stars. Domain-specific entities without retraining; gate behind `[ner-gliner]`. Siblings: **GLiREL** ([repo](https://github.com/jackboyla/GLiREL)) for zero-shot relation extraction (MIT, v1.2.1, 274 stars); **gliner-multitask** model (HuggingFace: `knowledgator/gliner-multitask-large-v0.5`) for NER + RE + classification in one pass — no separate repo, load via GLiNER library. Two independent successors to evaluate: **GLiNER2** ([repo](https://github.com/fastino-ai/GLiNER2)) — first-party (Fastino AI) 205M CPU-only model consolidating GLiNER + GLiREL + gliner-multitask into one model and one dependency (Apache-2.0, v1.3.2, ~1.7k stars, EMNLP 2025); also overlaps §6. And **GLiFormer** (see row below) — Knowledgator's own consolidation attempt. Worth a three-way consolidation benchmark at [§0.4.0](../roadmap.md#040--adapters) before either displaces the trio above — tracked in [issue #197](https://github.com/qte77/doc-pipeline-engine/issues/197). *(verified 2026-08-09; GLiNER2 added 2026-08-09)* |
| **GLiFormer** ([repo](https://github.com/Knowledgator/GLiFormer)) | Schema-conditioned encoder: NER + classification + joint relation extraction + nested-JSON structuring + embeddings in one DeBERTa-based model (base 264M / large 576M); labels/schema passed at inference time, no autoregressive decoding. Dedicated layout checkpoint extracts fields from a PDF using **both text and word bounding boxes** (`layout_model.parse_pdf()`, coords normalized 0–1000) — a direct PDF+bbox path, not just plain-text extraction | Apache-2.0 | Python + torch (`pip install gliformer`); CPU or GPU | local | **Candidate (Comprehensive)** — released 2026-09-16 by Knowledgator (same org as `gliner-multitask` above). Vendor-reported 91.10 F1 (large) on order-free/boundary-tolerant nested-JSON extraction, competitive with GPT-5-mini — no independent benchmark yet and no long-document/large-table stress test comparable to ExtractBench (§6). Confirmed gap (repo README, 2026-09-19): **no table or technical-drawing extraction** mentioned anywhere — test explicitly before relying on it for tabular data. Overlaps GLiNER2's consolidation goal (see GLiNER row); also see §6 below for its Pydantic-native schema-extraction head. Its PDF+bbox layout path may overlap docling's layout-ownership role ([ADR-0011](../adr/0011-content-layout-owned-by-docling.md)) rather than complement it — resolve ownership if this is ever wired. Benchmark tracked in [issue #197](https://github.com/qte77/doc-pipeline-engine/issues/197). *(verified against repo README 2026-09-19)* |
| **Flair** | Contextual string embeddings NER | MIT | Python + torch (300 MB–1 GB) | local | **Avoid** — last release v0.15.1 (2025-02-05), last push 2025-06-12, 14.4k stars; the maintenance gap is wider than previously recorded. Superseded by the GLiNER family for this pipeline's zero-shot use case. Drop if GLiNER is adopted; keep only for supervised CoNLL-style models not covered by GLiNER. *(verified 2026-08-09)* |
| **outlines** ([repo](https://github.com/dottxt-ai/outlines)) / **outlines-core** ([repo](https://github.com/dottxt-ai/outlines-core)) | Constrained LLM decoding for structured NER | Apache-2.0 | Python + torch + local LLM | local (with local model) | **Candidate (local-LLM)** — core runtime split into `outlines-core` (Apache-2.0, v0.2.14, 291 stars); `outlines` v1.3.3 (2026-08-06) remains the user-facing package. Pairs with Ollama/vLLM; no cloud calls. *(verified 2026-08-09)* |
| **instructor** ([repo](https://github.com/567-labs/instructor)) | Structured output via LLM function-calling | MIT | Python; OpenAI-compatible API | **cloud by default** (local with Ollama/litellm) | **Opt-in only** — v1.15.4 (2026-06-28), 13k stars. v1.x added native `ollama` and `litellm` backends — pointing at local vLLM/Ollama makes this local-compliant. Still gate behind `[ner-llm]` and require explicit endpoint config; default remains cloud. Sibling: **ContextGem** ([repo](https://github.com/shcherbak-ai/contextgem)) — Apache-2.0, v0.26.0 (2026-07-28), 1.9k stars. A heavier Aspect/Concept framework over LiteLLM with a Pydantic-accepting `JsonObjectConcept.structure`, plus built-in paragraph/sentence reference tracking and LLM-generated justifications; same cloud-by-default posture as this row. Its own `DocxConverter` is deprecated (removed at v1.0.0) in favour of consuming docling/MarkItDown output, so it adds no ingest capability and does not touch [ADR-0011](../adr/0011-content-layout-owned-by-docling.md). Landscape only — a heavier sibling of instructor, not a new capability class; benchmark against instructor before giving it a dedicated row. *(verified 2026-08-09; ContextGem added 2026-08-09)* |

**Notes** — Data-locality is the critical axis. spaCy is the safe default. instructor/outlines are the precision ceiling; both require explicit opt-in. Cloud NER calls must be refused under [§0.5.0](../roadmap.md#050--domain-packs) `local-only` profile. instructor v1.x with Ollama/litellm can satisfy `local-only` if endpoint is explicitly set; still requires opt-in gate.

## 4. RAG indexing

Framework vs vector store are orthogonal. Recommended default: LlamaIndex (framework) + Chroma (store) — both Apache-2.0/MIT, embedded, no server.

| Tool | Role | License | Runtime | Locality | Verdict |
| --- | --- | --- | --- | --- | --- |
| **llama-index-core** | RAG framework + ingestion pipeline | MIT | Python | local (LLM calls configurable) | **Primary (framework)** — `VectorStoreIndex` wraps any store. |
| **Haystack (haystack-ai)** ([repo](https://github.com/deepset-ai/haystack)) | RAG pipeline orchestration | Apache-2.0 | Python | local | **Alternative** — **v3.0.0 stable (2026-07-20)**, 26.1k stars. Major rewrite superseding the v2 line (which topped out ~v2.31.0). Deeper pipeline graph; the "prefer LlamaIndex unless the consumer already uses Haystack" recommendation stands for now, but re-verify once v3 has a few point releases behind it — see [Open questions](#open-questions). *(verified 2026-08-09)* |
| **Chroma (chromadb)** ([repo](https://github.com/chroma-core/chroma)) | Embedded vector store | Apache-2.0 | Python; optional native HNSW | local | **Primary (store)** — v1.5.9 (2026-05-05), 28k stars. Zero-server, embedded, no Docker. v0.5+ added native BM25 + vector hybrid search — reduces the gap that txtai was filling; reassess txtai candidacy. |
| **Qdrant client** | Client for Qdrant server | Apache-2.0 | Python; needs server or cloud | local server or cloud | **Optional** — better multi-tenant story; overkill for embedded default. |
| **FAISS** | Flat + ANN index | MIT | Python + native (~50 MB CPU) | local | **Candidate** — fastest CPU ANN; less ergonomic than Chroma for metadata filtering. |
| **txtai** | All-in-one embeddings + index + RAG | Apache-2.0 | Python + sentence-transformers | local | **Candidate (light)** — lower integration surface than LlamaIndex. Candidacy weakened by Chroma v0.5+ native BM25 hybrid search. |
| **LightRAG** ([repo](https://github.com/HKUDS/LightRAG)) | Graph-augmented RAG with KG construction | MIT | Python + torch + local/cloud LLM | local (LLM calls configurable) | **Candidate (graph-RAG)** — v1.5.6 stable (2026-08-06), 38.7k stars. Pairs vector + graph retrieval; builds entity KG from documents. Evaluate alongside LlamaIndex for §0.5.0 cross-doc graph use cases. *(verified 2026-08-09)* |
| **nano-graphrag** ([repo](https://github.com/gusye1234/nano-graphrag)) | Lightweight GraphRAG reference impl | MIT | Python | local | **Candidate (light graph-RAG)** — v0.0.8 (2024-10-01, corrected from a previously-recorded 2026-01-27; no release since), 4.0k stars. Simpler alternative to LightRAG for single-domain graph use, but treat the maintenance signal as weak. *(verified 2026-08-09)* |
| **Microsoft GraphRAG** ([repo](https://github.com/microsoft/graphrag)) | Reference graph-RAG pipeline — entity/community graph extraction + hierarchical summarization | MIT | Python | local (LLM calls configurable) | **Candidate (graph-RAG reference impl)** — v3.1.1 (2026-07-18), 35k stars. Microsoft's own README frames it as "a demonstration… not an officially supported Microsoft offering", a weaker maintenance guarantee than the star count implies. Value here is as the reference implementation both LightRAG and nano-graphrag benchmark against — evaluate as a baseline, not a drop-in. *(added 2026-08-09)* |
| **PageIndex** ([repo](https://github.com/VectifyAI/PageIndex), [site](https://pageindex.ai)) | A third retrieval paradigm — neither vector nor graph-KG: builds a hierarchical tree index from document layout (tree structure extracted without an LLM; an LLM only summarizes/refines nodes), then retrieval is LLM reasoning over that tree instead of embedding-similarity search | MIT | Python ≥3.10 (`pip install pageindex`); optional `anthropic`/`claude`/`openai` extras | local (LLM calls configurable) | **Candidate** — v0.2.22 (2026-10-08), ~39k stars. Tree-build step runs fully on-machine for text-based PDFs; retrieval still needs an LLM API call (OpenAI/Anthropic by default) — self-hosted/Ollama/vLLM backend support is **unconfirmed** (README hints "configure other models" without specifics), so this sits at the same "local (LLM calls configurable)" tier as LightRAG/Microsoft GraphRAG above, not alongside strictly local tools, until resolved. "PageIndex Cloud" (hosted OCR for scanned docs) is a separate, optional, cloud-only add-on, cleanly severable from the core. Structural note: its layout-derived tree maps directly onto `CanonicalDoc.root` (already a layout tree in this pipeline's own contract) — a stronger integration argument than usual. Benchmark tracked in [issue #220](https://github.com/qte77/doc-pipeline-engine/issues/220). *(added 2026-10-09)* |

## 5. Normalization to CanonicalDoc

| Source / tool | What it provides | Gap vs `CanonicalDoc` | License | Verdict |
| --- | --- | --- | --- | --- |
| **docling `DoclingDocument`** ([repo](https://github.com/docling-project/docling)) | Hierarchical doc tree with headings, tables, figures, text blocks; JSON-serializable | Missing `source_sha256`, `built_at`, `tier_summary`; table/figure refs need mapping to `root` leaves | MIT | **Primary normalization source** — richest structural fidelity; thin adapter adds provenance + tier split. v2 changed table/figure serialization mid-2025; review `v2_normalize` adapter and test fixtures against v2.95.0 schema before next release. |
| **docling-core** ([repo](https://github.com/docling-project/docling-core)) | Schema-only sub-package (types, validators, serializers for `DoclingDocument`) split from docling main; Python-native, no torch | No extraction logic; pair with docling for actual normalization | MIT | **Candidate (light import)** — v2.91.0 (2026-08-06), 274 stars. Lighter import for adapters that only need the type definitions without pulling torch; avoids transitive torch dependency at import time in process-stage adapters. *(verified 2026-08-09)* |
| **unstructured element schema** | Flat list of typed elements (Title, NarrativeText, Table, Image, …) | No hierarchy; reconstruct from sequence; no provenance | Apache-2.0 | **Secondary** — reconstruct `root` via heading-indent heuristic. Lossier than docling. |
| **Pandoc AST** (via `pypandoc`) | Universal AST; 40+ formats | Pandoc binary GPL; AST is Haskell-native JSON; no provenance | GPL-2+ (Pandoc); MIT (`pypandoc`) | **Optional** — for Office/Markdown/RST sources docling handles poorly. Pandoc binary called as subprocess (does not link), but document the GPL gate. |
| **custom normalizer (in-house)** | Adapter per backend → `CanonicalDoc`; provenance, sha256, tier split baked in | n/a — we own the schema | n/a (our code) | **Required** — load-bearing contract enforcer regardless of upstream source. |

**Notes** — `CanonicalDoc.root` encodes a tree, not a flat list. docling's `DoclingDocument` is the closest existing schema; a thin wrapper adds the four missing fields. `tier_summary` is our invention — no existing tool produces it. The normalizer stage always generates it from `root` via the Quick/Comprehensive tier logic.

- `v2_normalize` reconstructs a flat heading tree from the Kreuzberg-extracted plain text via three regex families (formal-prefix `SECTION`/`SEC.`/`CHAPTER`/`ARTICLE`/`PART`, numbered `5.1 Title`, glued numbered `1Title`) with a 50% density-cap fallback to single-leaf. Real nested hierarchy and docling-based normalize remain deferred to [§0.5.0](../roadmap.md#050--domain-packs) Comprehensive tier.

## 6. Schema-templated extraction

Given a JSON schema template, return JSON conforming to that template. Distinct from §3 NER (entity-span tagging) and from naive prompted-LLM extraction (no schema guarantee). Maps onto `AnalysisReport` (claims, entities, relations, citations) and the structured fields of `CanonicalDoc`.

| Tool | Approach | License | Runtime | Locality | Verdict |
| --- | --- | --- | --- | --- | --- |
| **NuExtract3** | 4B VLM fine-tuned for schema-templated extraction (built on Qwen3.5-4B) | Apache-2.0 | Python + transformers; GGUF Q4_K_M ~2.71 GB CPU; ~8 GB VRAM BF16 | local | **Candidate (`external/` benchmark first)** — schema fit for `AnalysisReport` / `CanonicalDoc`; CPU-feasible but seconds-per-doc on Q4. Land as `external/nuextract/run_oneshot.py` benchmark; promote to in-process leg if quality justifies. |
| **LangExtract** ([repo](https://github.com/google/langextract)) | LLM-driven structured extraction with exact character-offset source-span grounding; few-shot schema via `ExampleData`/`Extraction` objects | Apache-2.0 | Python; local inference via a built-in Ollama interface, or cloud Gemini | local (Ollama) or cloud (Gemini) | **Candidate (provenance / local-LLM)** — v1.6.0 (2026-07-02), 38k stars. The only §6 tool with built-in **exact source-span grounding**, which maps onto `CanonicalDoc.Node.source_refs` and `AnalysisReport` citations without a heuristic re-alignment step. Its `ExampleData`/`Extraction` schema needs a thin adapter to Pydantic — the same integration cost as NuExtract3. Land as an `external/langextract/run_oneshot.py` benchmark alongside NuExtract3 before promoting. *(added 2026-08-09)* |
| **GLiFormer** (cross-ref §3) | Nested-JSON schema-conditioned structuring head — encoder, non-generative; schema/labels passed at inference, order-free/boundary-tolerant matching. Structured output validates **directly against nested Pydantic models** (e.g. company → departments → employees in one call) | Apache-2.0 | Python + torch; CPU or GPU | local | **Candidate** — full profile in §3. Its non-generative single-pass architecture sidesteps NuExtract3's ExtractBench truncation failure mode on long documents *by construction*, but that is architectural reasoning, not a tested claim — GLiFormer's own published benchmark is a 500-example nested-JSON set, not a long-document/enormous-table stress test. Native Pydantic validation is a lower integration cost than NuExtract3's `convert_json_schema_to_nuextract_template()` adapter or LangExtract's `ExampleData`/`Extraction` adapter — worth weighing alongside the accuracy comparison, not just F1. Benchmark alongside NuExtract3/LangExtract at [§0.4.0](../roadmap.md#040--adapters) before drawing conclusions — tracked in [issue #197](https://github.com/qte77/doc-pipeline-engine/issues/197). *(verified against repo README 2026-09-19)* |
| **Jev / TypeSafe System One** ([site](https://www.jevai.org/), [announcement](https://typesafe.ai/blog/introducing-system-one-models-and-jev)) | Typed bounded-label decisions with calibrated confidence, single parallel pass (not schema-conditioned JSON extraction from unbounded text) | Proprietary | Cloud API only; early access / waitlist | cloud-only | **Avoid** — proprietary, API-only, no self-hosting, no published pricing/SLA, no independent benchmark confirmation. Task shape is classification/routing over a known bounded label set (its own published cases: intent routing, invoice classification, content moderation, claim support/contradict/no-mention scoring), not open-ended extraction from document text — not a substitute for anything in this table. Speculative future fit only (e.g. scoring `AnalysisReport.claims` as supported/contradicted/no-mention, or Quick/Comprehensive tier routing) if a pipeline gap ever forces it. Don't-adopt decision tracked in [issue #196](https://github.com/qte77/doc-pipeline-engine/issues/196). *(added 2026-09-19)* |
| **outlines** (cross-ref §3) | Constrained decoding over any local LLM | Apache-2.0 | Python + torch + local LLM | local | See §3 — generic constrain-anything path with general-purpose LLMs. |
| **instructor** (cross-ref §3) | Function-calling structured output | MIT | Python; OpenAI-compatible API | cloud-by-default | See §3 — opt-in cloud path; respect `local-only` profile. |

**Notes** — NuExtract3 differentiates by being a *fine-tuned* dedicated extraction model (single weights file), where `outlines + local-LLM` is the *generic-LLM constrained-decoding* path and `instructor` is the *cloud-function-calling* path. NuMind ships a `convert_json_schema_to_nuextract_template()` helper that maps Pydantic schemas to NuExtract templates with a thin type-vocabulary adapter (`verbatim-string` / `date-time` / enums / arrays).

NuExtract3 is a vision-language model — it can read PDFs as images directly, so it overlaps slightly with `Extract` for born-digital and scanned PDFs. The recommended pipeline position is still **downstream of Kreuzberg** (Kreuzberg supplies text+layout; NuExtract3 maps text → schema), but a text-skipping VLM mode is available for scans where Kreuzberg / Tesseract struggle.

Self-reported benchmarks (NuMind, ~600-doc internal set): NuExtract3 at 0.651 vs Qwen3.5-9B at 0.479 and Qwen3.5-4B at 0.417 — outperforms general LLMs ~2× its size on schema-compliance.

**A benchmark from outside NuMind now exists and it is unflattering** *(added 2026-08-09; heading reworded 2026-12-31)*. ExtractBench ([arXiv:2607.29677](https://arxiv.org/abs/2607.29677), submitted 2026-07-31, revised 2026-08-05) evaluates schema-guided extraction over 4,869 pages / 370 enterprise documents / 67 document types, with NuExtract3 among six self-hosted VLMs tested. NuExtract3 scores **47.9% unified value-F1 overall**, and degrades sharply with document scale: 54.4% on short docs (L1), 39.3% on medium (L2), **8.9% on long documents (L3)**, and **3.7% on enormous tables (S4)**. The paper's general finding — models "truncate record lists on long ones" — is the failure mode that matters most for this pipeline, since `AnalysisReport` targets whole documents rather than short excerpts.

**ExtractBench is vendor-authored** *(added 2026-12-31)*. It is independent of NuMind but not vendor-neutral: its [repo](https://github.com/run-llama/ExtractBench) belongs to the LlamaIndex GitHub organisation, the datasets are published under `llamaindex/` on Hugging Face, and LlamaExtract, a LlamaIndex product, is ranked on its leaderboards. The same applies to the companion **ExtractBench Pro** ([details](https://github.com/run-llama/ExtractBench/blob/main/docs/extractbench-pro.md)): 100 synthetic documents (2,622 pages, 86 document types) derived from real long-tail ones, grouped into interpretation rules, custom terminology, conditional aggregation, relational diagrams, charts and maps, and long single pages (only 7 documents). On its leaderboard as read on 2026-12-31, the highest share of error-free documents under the 30-minute limit was 74% (a specialised extraction API). The best coding agent reached 59% under that limit and 60% with no time limit, which the benchmark runs as a three-hour window. Rows are added by pull request from submitters' own runs: going by the committers' GitHub profiles, the 74% row came from a PageIndex staff member, the current Extend figures from an Extend researcher, and the other changes from two LlamaIndex staff members, both paper authors. None of the rows were reproduced here. The paper ([arXiv:2611.33791](https://arxiv.org/abs/2611.33791), v1 of 2026-11-25) reports that no system extracted more than 61% of documents error-free, and that the strongest coding agents beat the specialised APIs on perfect-document rate and value F1, at a higher cost per page. Since v1, updated specialised-API results (66% and 65%, 2026-12-15) and a 74% row (2026-12-18) have passed the best coding agent's 60%, so on the error-free share the leaderboard no longer matches the paper's ranking *(paper abstract and leaderboard history verified 2026-12-31)*.

Treat NuMind's 0.651 as an upper bound on easy inputs, not a representative score. `external/nuextract/run_oneshot.py` should adopt ExtractBench's hard splits (long-document, enormous-table) as its pass/fail bar rather than NuMind's internal set, and no promotion to an in-process leg should happen on the strength of the vendor numbers alone.

## What "canonical" means concretely

Three load-bearing claims a `CanonicalDoc` makes that downstream stages rely on:

1. **Provenance is exact** — `source_sha256` is the cryptographic hash of the *bytes* that were extracted; `built_at` is the normalization timestamp. Together these identify which input + which extractor run produced this doc.
2. **`root` is a tree** — heading hierarchy is preserved as nested structure, not as a flat element list. This is what enables tier-aware summarization (Quick = top headings + key claims; Comprehensive = full tree).
3. **`tier_summary` is precomputed** — analysis stages do not re-derive it. This decouples downstream stages from the normalization choice and makes Quick output cheap.

## See also

- [../prototype/plan.md](../prototype/plan.md) — how the chunking, NER, and normalization candidates surveyed here get exercised in the v1 dual-variant prototype.

## Open questions

- Does `CanonicalDoc.root` need a stable node-ID scheme so `AnalysisReport` citations can round-trip back to source nodes?
- Default embedding model for the Chroma/LlamaIndex path — `all-MiniLM-L6-v2` (~80 MB CPU) or larger? Determines whether GPU is required for Comprehensive RAG.
- Should `tier_summary` carry pre-computed entity spans, or are entities always derived at analyze time? Affects whether NER lives in process or analyze.
- Pandoc binary GPL: confirm subprocess invocation (no linking) is acceptable for Apache-2.0 distribution, or gate behind `[pandoc]`.
- Does NuExtract3 deserve its own pipeline leg (`nuextract`) when contracts stabilize in v0.3+, or stay an `external/` benchmark? Decision gated on the benchmark numbers from `external/nuextract/run_oneshot.py` (follow-up). ExtractBench's 8.9% long-document / 3.7% enormous-table results (§6) materially weaken the case — recommended default: adopt ExtractBench's hard splits as the pass bar and keep NuExtract3 in `external/`.
- Haystack v3.0.0 is a major rewrite since this file's v2 pin — does "prefer LlamaIndex unless the consumer already uses Haystack" still hold? Recommended default: keep the recommendation, recheck at [§0.4.0](../roadmap.md#040--adapters) once v3 has a few point releases.
- Should GLiNER2 or GLiFormer replace the GLiNER + GLiREL + gliner-multitask trio (one model, one dependency), or run alongside it? Two independent consolidation candidates now exist (GLiNER2: Fastino AI, 205M, CPU-only; GLiFormer: Knowledgator, 264M/576M, adds a nested-JSON structuring head overlapping §6). Recommended default: benchmark all three approaches at §0.4.0 before consolidating — tracked in [issue #197](https://github.com/qte77/doc-pipeline-engine/issues/197).

## References

### Chunking

- langchain-text-splitters: <https://github.com/langchain-ai/langchain/tree/master/libs/text-splitters>
- llama-index node parsers: <https://github.com/run-llama/llama_index>
- semantic-chunker: <https://pypi.org/project/semantic-chunker/>
- unstructured: <https://github.com/Unstructured-IO/unstructured>
- chonkie: <https://github.com/chonkie-inc/chonkie>

### Tables / figures

- pdfplumber: <https://github.com/jsvine/pdfplumber>
- Camelot: <https://github.com/camelot-dev/camelot>
- img2table: <https://github.com/xavctn/img2table>
- table-transformer: <https://github.com/microsoft/table-transformer>
- gmft: <https://github.com/conjuncts/gmft>
- marker: <https://github.com/datalab-to/marker>
- surya: <https://github.com/datalab-to/surya>

### NER

- spaCy: <https://github.com/explosion/spaCy>
- GLiNER: <https://github.com/urchade/GLiNER>
- GLiNER2: <https://github.com/fastino-ai/GLiNER2>
- GLiFormer: <https://github.com/Knowledgator/GLiFormer>
- GLiREL: <https://github.com/jackboyla/GLiREL>
- ContextGem: <https://github.com/shcherbak-ai/contextgem>
- Flair: <https://github.com/flairNLP/flair>
- outlines: <https://github.com/dottxt-ai/outlines>
- outlines-core: <https://github.com/dottxt-ai/outlines-core>
- instructor: <https://github.com/567-labs/instructor>

### RAG indexing

- LlamaIndex: <https://github.com/run-llama/llama_index>
- Haystack: <https://github.com/deepset-ai/haystack>
- Chroma: <https://github.com/chroma-core/chroma>
- Qdrant client: <https://github.com/qdrant/qdrant-client>
- FAISS: <https://github.com/facebookresearch/faiss>
- txtai: <https://github.com/neuml/txtai>
- LightRAG: <https://github.com/HKUDS/LightRAG>
- nano-graphrag: <https://github.com/gusye1234/nano-graphrag>
- Microsoft GraphRAG: <https://github.com/microsoft/graphrag>
- PageIndex: <https://github.com/VectifyAI/PageIndex>

### Normalization

- docling: <https://github.com/docling-project/docling>
- docling-core: <https://github.com/docling-project/docling-core>
- pypandoc: <https://github.com/JessicaTegner/pypandoc>

### Schema-templated extraction

- NuExtract3: <https://huggingface.co/numind/NuExtract3>
- NuExtract3-GGUF: <https://huggingface.co/numind/NuExtract3-GGUF>
- NuMind models: <https://huggingface.co/numind>
- LangExtract: <https://github.com/google/langextract>
- ExtractBench (arXiv:2607.29677): <https://arxiv.org/abs/2607.29677>
- ExtractBench and ExtractBench Pro (repo): <https://github.com/run-llama/ExtractBench>
- ExtractBench Pro (arXiv:2611.33791): <https://arxiv.org/abs/2611.33791>
