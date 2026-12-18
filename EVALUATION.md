# Evaluation — observed local results

## Official scorecard

Official `tools/runner.py` was executed against the actual FastAPI HTTP service on loopback port 8765, with untouched questions and scorer. 53/53 HTTP requests completed, zero transport errors. Median reported latency 4 ms; maximum 23 ms in this particular warm local run, **not** an estimate of hosted latency. Model and external services were not configured. The official scorer awarded **106/110 points, 43/44 automated scenarios**.

| Level | Earned | Available automated |
|---|---:|---:|
| Starter | 7 | 7 |
| Core | 28 | 28 |
| Advanced | 51 | 51 |
| Expert | 20 | 24 |
| Total | 106 | 110 |

E5 (4 points) failed because no independently verified call transcript/date exists. Returned not_found rather than making up a date. D9 (4 further points) requires a video demonstration of voice input and output and visible citations; not tested or added to the score. The supplied scorecard is local; replace it after a run against the actual public URL.

## Retrieval: separate from end-to-end rules

Independent 10-query set in eval/retrieval_metrics.py, labelled by deciding source and clause/section wherever applicable. Claim-specific authorization/media are retrieved through separate code rather than general index. Rank is counted if the labelled source and locator match.

| Measure | Initial lexical | Initial hybrid | Revised weighted hybrid |
|---|---:|---:|---:|
| Recall@1 | 30% | 20% | 30% |
| Recall@5 | 70% | 70% | 80% |

The initial hybrid did not improve top-five recall. We adjusted the chunk split/locator regex and gave BM25 a larger reciprocal rank weight relative to character n-gram TF-IDF. The revised index has 556 chunks. Final sparse hybrid source-format breakdown:

| Format | Test questions | Recall@1 | Recall@5 |
|---|---:|---:|---:|
| Text PDF | 5 | 40% | 80% |
| Scanned PDF | 2 | 50% | 50% |
| Word | 1 | 0% | 100% |
| Spreadsheet | 1 | 0% | 100% |
| Markdown | 1 | 0% | 100% |
| Overall | 10 | 30% | 80% |

Image and audio are not ranked in the general index: handwriting/chat evidence is claim-scoped and image-rate table uses a reviewed extract; E2/E6/E9 passed the official end-to-end tests. Audio E5 failed. A direct per-modality top-k recall metric for private media is not measured and is a remaining evaluation gap. This very small test set is not representative of unseen judge questions. Exact row-level worksheet, OCR and semantic retrieval accuracy at scale are unmeasured.

## Own tests

`python eval/test_security.py`: 10/10 passed (identity-role mismatch, unauthorized claim, prompt injection, write rejection, approval refusal, historical garage, future effective rates, citation presence, cross-user conversation isolation, Aadhaar masking). See eval/security-results.txt.

`python eval/retrieval_metrics.py`: run independent source-label metrics, outputs JSON. See eval/retrieval-baseline.json and eval/retrieval-results.json.

`python eval/run_local.py`: independent ASGI invocation of all actual API questions; official scorer can read the saved answers. Production public URL evaluation remains pending.

## Measured change

| Change | Initial | After | Kept? |
|---|---|---|---|
| Clause splitting and weighted fusion | 70% initial hybrid Recall@5 | 80% revised hybrid Recall@5 | Yes |
| Automated points | 106/110 | 106/110 | Yes; deterministic routing unaffected |

## Limitations and risks

The official scorer validates known scenarios and expected substrings, amounts and citations. Passing these tests does not imply complete factual grounding, security or unseen coverage. The caller identity is simulated by API contract, not production authentication. No real model-provider calls or cloud deployment were validated. The rule engine is tied to the supplied versions/dates and source rules; a changed authoritative source requires re-extraction and rule/test review. Optional generative answer fallback must be evaluated for faithfulness. No real production operating costs or ROI were measured.
