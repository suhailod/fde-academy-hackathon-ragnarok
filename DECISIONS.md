# Architecture decisions

## ADR 01 — Code for financial and access operations
- Context: claim payout must match within ₹1; any private leak fails.
- Options: LLM-generated calculations/SQL vs deterministic tools and parameterized SQL.
- Choice: explicit code, read-only SQLite, role and ownership checks. B4 independently computes ₹35,970, and B5/B6/B7/D5/D6 pass.
- Trade-off: rules require maintenance as policies change; intent parser cannot understand every paraphrase.
- Revisit: versioned machine-readable rule registry plus curated unseen tests.

## ADR 02 — Index only authorized governing evidence
- Context: archive, draft, other insurer, damaged, protected and planted instructions coexist.
- Options: single unfiltered vector store vs separate general index and record-specific tools.
- Choice: issued public/general sources only; per-claim and SIU controlled tools; OCR hash cache and visual verification of difficult extracts.
- Trade-off: broad retrieval excludes certain data types; source-specific processors are necessary.
- Revisit: full provenance graph, automated visual extraction confidence and authorization-aware indexing.

## ADR 03 — Sparse fusion first, optional model for general ambiguity
- Context: free quotas and short deadline; no available model credentials in build environment.
- Options: hosted embedding/reranker service, dense local model, offline lexical/character features.
- Choice: BM25 with character n-gram TF-IDF weighted rank fusion; deterministic templates; optional model fallback bounded by timeout. Measured retrieval separately rather than assuming hybrid always improves.
- Trade-off: lexical signals may miss meaning; no neural embeddings and no live model test.
- Revisit: improve clause splitting, add BGE or equivalent embeddings, measure recall on unseen paraphrases.

## ADR 04 — Fail safely for audio and corrupted evidence
- Context: no verified ASR output available for recorded helpline call.
- Options: infer from expected answer vs return not_found.
- Choice: decline to invent call date; provide offline Whisper review workflow. E5 loses four points.
- Trade-off: 106/110 instead of a perfect automated score.
- Revisit: obtain actual transcription and verify against recording, rerun official scorer.

## ADR 05 — Single endpoint and simple deployable container
- Context: official runner and judges use POST /ask; one portable deployable app preferred.
- Choice: FastAPI plus a static browser interface in one Docker image.
- Trade-off: conversation memory is process-local; demo role simulation is not SSO.
- Revisit: production token validation, distributed conversation state, observability and robust rate limits.
