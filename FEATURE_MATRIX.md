# Feature verification matrix

The evidence column identifies the scope of each status.

|Feature|Status|Evidence and limits|
|---|---|---|
|Windows setup, launch, conflict, stop|Verified working|Clean venv, compiled app, health, duplicate launch rejected, matching listener stopped|
|SQLite initialization and backup|Verified working|Temporary database and integrity-checked roundtrip. Whole-machine recovery untested|
|Windows key protection|Verified working|Legacy Fernet key wrapped and reopened under same account|
|Real OAuth, Analytics, upload and scheduling|Requires external authorization|No owner tokens or real-channel rows found. No real mutation|
|API pagination and refresh|Partially working|Mocked two playlist pages, analytics timeout and expired token refresh. No live quota or large history test|
|Studio CSV|Partially working|English headers, optional metrics, stable missing-ID import, missing dates. Partial exports and localized headers need more work|
|Audit, categories and opportunity score|Partially working|Sample clustering, cohort rules, known factors and weights tested. No personal strategy without real data|
|Calendar and memory|Verified working|Sample calendar creation and stored preferences exercised|
|Public feeds|Verified working|Public YouTube feed returned 15 entries and Google News returned 2 headlines. Fixture tests cache and offline behavior|
|Competitor discovery and trend inference|Partially working|Manual addition and feeds. No reliable market saturation model|
|Ollama|Implemented but untested|Schema and malformed-response handling tested with a stub. Model absent|
|Template scripts and SEO|Partially working|Deterministic copy can be generic. Demo scripts and metadata were curated|
|Research|Partially working|Wikipedia summary retrieval and creator manifests. No comprehensive contradiction or price verification|
|Narration|Partially working|English SAPI, English Edge and Egyptian Salma worked. Shakir failed on full script. MSA and manual UI flow need listening tests|
|Piper synthesis and forced alignment|Missing|Adapter and word alignment unavailable|
|Rendering|Verified working|CPU H.264, AAC, mov_text, landscape and portrait verified by FFprobe|
|NVENC on test laptop|Broken|Bundled encoder requires API 13.1 and detected driver exposes 13.0. CPU fallback works|
|Scene editing and professional production|Partially working|Full-frame original artwork, motion and scene changes. Limited visual variety. No reliable gameplay editing or subject tracking|
|Thumbnails and assets|Partially working|Six Arabic variants and duplicate/license tests. No full visual editor or legal clearance|
|Shorts|Partially working|Vertical generation and extracted MP4 tested. Hook selection heuristic, no retention-aware reframing|
|Technical QA and approval gate|Partially working|Checksums, changed-package rejection, stream tests. Editorial and licensing reviews remain manual|
|Queue, scheduler and recovery|Partially working|Paused, failed, recovered and approved batch tests. Long-running clock schedules and hard power loss untested|
|Learning|Partially working|Sample snapshots label observed ages. Exact milestone data unavailable|
|Dashboard|Partially working|All 12 pages, backup, audit, Shorts filter, scoring details, queue controls, restart, theme and RTL smoke. Translation and control coverage incomplete|
|Assistant, series manager, comments, monetization and cost center|Missing|No verified implementation|
|Autonomous publishing|Missing|Intentionally disabled. Owner approval mandatory|
|CI|Partially working|Windows workflow started on GitHub. Check the latest remote run separately|
