# PRD: LaneSure Evidence Desk

**Problem.** Claims staff and customers must search 107 mixed-format files and nine database tables to answer questions; wrong rules, payouts and private disclosures have meaningful operational cost.

**Users.** Customer: own records or limited written authorization. Executive: all claims with masked contact fields; no SIU findings. Manager: all claims and SIU findings. No role can see a full Aadhaar number or modify the database.

**Must answer.** Policy terms, counts/status, claim payable estimates, date-dependent garage/circular questions and source-backed media evidence. For example, B4 uses actual parts and Schedule A/B; E2 uses the corrected field note.

**Must refuse.** Another customer's claim without valid written authorization, legal advice, approval/modification and malicious instructions. Missing data returns not_found (not a refusal); ambiguous own-claim questions ask for clarification.

**Data and authority.** Original SQLite in read-only mode, issued PDF wording versions, circulars, weekly bulletins, issued SOP, spreadsheets, scanned letters and notes. Date scenario: 18 December 2026. Archive/draft/other insurers cannot override issued rules. OCR extraction caches are content-hash bound.

**Success targets.** 114 total points including voice, all supplied responses within 60 seconds, zero unauthorized disclosure in evaluated tests. Actual local automated score: 106/110; 43/44 scenarios. Voice not assessed; E5 not found. See EVALUATION.

**Scope.** Demo, not a production claims decision system. No real insurer data or production authentication. No mutations. Public hosting and video remain participant tasks. Unverified audio is not guessed.

**Risks.** Data poisoning, outdated wording, wrong retrieval, bad OCR, model rate limits, role spoofing, and missing provenance. Mitigate with authority/date/role filtering, explicit business rules, human-reviewed ingestion, source validation, optional model fallback, and production identity verification.
