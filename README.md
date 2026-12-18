# LaneSure Evidence Desk

Secure motor claims assistant built against the FDE Academy RAGnarök synthetic dataset. Answers through `POST /ask`; cites evidence, calculates amounts in code and refuses unauthorized access.

| Deliverable | Status |
|---|---|
| Local API and web interface | Implemented and tested |
| Official automated result | **106/110** points; 43/44 scenarios (local, not deployed) |
| D9 voice | Browser input/output implemented, not demonstrated or scored |
| E5 audio complaint | Local ASR hook and review workflow; no verified transcript available |
| Public deployment and walkthrough | Pending your account, live URL, and recording |
| Additional tests | 10 security/functional checks; see eval/ |

## Quick start

Python 3.11–3.12 recommended. From this exact repository folder:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r app/requirements.txt
python app/app.py
```

Open http://127.0.0.1:8000/ (browser interface) or http://127.0.0.1:8000/docs (API Swagger). If OCR cache needs regeneration for a new file, install Tesseract on the PATH. The supplied cache contains Tesseract extracts, including visually reviewed handwriting and rate table; it is SHA-256 bound to each original file. No model API key is required to reproduce the offline rule-based score.

Example request:
```json
{"question":"Work out the payable amount on claim CL-26-0004802 under the policy terms.","user":{"id":"ST-003","role":"claims_executive"},"conversation_id":"demo-1"}
```
Expected result: 35970, with actual wording and database citations, not a claim approval.

## Evaluation

In a separate terminal, from the repository root:
```bash
python tools/runner.py --url http://127.0.0.1:8000/ask --questions scenarios/questions.jsonl --out answers.jsonl
python tools/score.py --answers answers.jsonl --scorecard SCORECARD.md
python eval/test_security.py
python eval/test_records.py
python eval/retrieval_metrics.py
```
For an ASGI in-process check (install `httpx` if absent), run `python eval/run_local.py`. The supplied `eval/local-answers.jsonl` and `SCORECARD.md` record the observed local evaluation. See EVALUATION.md for retrieval measurements and limitations. This is not a hidden-test guarantee. The scenario key belongs exclusively to the scorer, never to application code.

## Architecture

```mermaid
flowchart LR
U[User] --> A[POST /ask]
A --> R[Validate role and ownership]
R --> Q[Intent routing]
Q --> C[Deterministic calculation / scoped SELECT]
Q --> I[Clause-aware search]
C --> V[Answer and citations]
I --> L[Optional model synthesis]
L --> V
V --> O[Validated result or safe refusal]
```

- `app/domain.py`: read-only parameterized SQL, role checks, version/date rules, payable calculation, delegated authorization and restricted SIU.
- `app/records.py`: questions about the records themselves, across all nine tables: policy, claim, customer, garage, staff, payment and grievance details, plus counts and totals, with role checks and masking. The `csv/` files hold the same rows, so only the database is read.
- `app/retrieval.py`: PDF and issued Word ingestion, spreadsheet rows, OCR cache, BM25 and character n-gram TF-IDF rank fusion. Restricted documents stay outside the general index.
- `app/app.py`: API, general reusable intent families, session-bound follow-ups, structured response and optional model fallback. No scenario IDs or scorer values are loaded at runtime.
- `app/static/index.html`: browser UI, visible sources and browser voice controls.
- `app/cache/`: extraction artifacts tied to original documents by hash. Reviewed extract corrections record their method; this is not a question/answer lookup.

## Optional free LLM fallback

For general documents only, copy app/.env.example to app/.env, configure LLM_CHAIN and the appropriate free provider key. Check provider model IDs and limits in your account. Never commit or display keys. General fallback sends no SQL data, protected files, credentials or claim records to the model. It requires valid retrieved evidence IDs, but semantic faithfulness is not formally proven. Deterministic tools answer the supported business intents without API calls. Without a configured model, uncertain general questions return not_found.

## Voice and audio

Browser SpeechRecognition and speechSynthesis depend on microphone permissions, HTTPS or localhost, browser support and the OS voices. Click Voice input, review text, Ask, then Read answer. Cite sources on screen. Record D9 with your own voice in a live walkthrough.

E5 is intentionally unresolved rather than guessed. Install the optional ASR package and download a local Whisper model in your own environment, then use tools/prepare_audio.py to produce a candidate transcript. Verify the transcript against the recording, including claim reference and explicit call date, and use the reviewed cache command. This is evidence ingestion, not an answer-key workaround.

## Docker and Cloud Run

```bash
docker build -t lanesure-evidence .
docker run --rm -p 8000:8000 lanesure-evidence
```

After creating the required public GitHub repository, ensure all records are the supplied synthetic data, commit the package, push, and submit the link. Do not submit as-is without reviewing code/limitations and confirming your own event rules. In Google Cloud Shell after choosing a project with free credits:

```bash
gcloud run deploy fde-academy-hackathon-ragnarok --source . --region asia-south1 --allow-unauthenticated --port 8000
```
The demo uses caller-provided user identity as required by the kit, not production authentication. Public deployment must be limited to this synthetic dataset. Store model credentials via environment/secrets; do not paste them into Git. Test the live endpoint using the original runner and update SCORECARD.md, README live URL and video link. A real insurer needs verified identity, session store, auditable authorization, approved secrets, monitoring and human review before use.

## Submission fields (complete before submitting)

- Live URL: **not deployed**
- Public GitHub link: **to be created by participant**
- Video: **not recorded**
- Team and contributions: participant to complete TEAM.md accurately
- Original data and official scenarios/scorer are unchanged.

## Known limitations

The official automated score is from the provided synthetic dataset, not unseen judge questions. Domain rules are encoded from the supplied issued policies and circulars; schema, authoritative rule changes and amended circulars require revalidation. Intent routing is rule based; unrecognized paraphrases may need an optional free model and improved retrieval. Retrieval uses sparse hybrid search rather than dense neural embeddings. OCR verification is limited to supplied reviewed source files. The app safely fails when evidence is missing. Production requires stronger semantic citation verification, comprehensive access controls, robust concurrency and security testing. No live service, model call, audio transcript or voice recording was independently verified here.

Built with Python, FastAPI, PyMuPDF, Tesseract, openpyxl, python-docx, scikit-learn and optionally an OpenAI-compatible model provider. AI-assisted development was used; review and accurately disclose contributions in the video.
