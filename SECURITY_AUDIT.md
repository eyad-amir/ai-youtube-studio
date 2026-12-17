# Security review

Scope includes cd2cf7f, the local FastAPI boundary, credential storage, upload path, queue, Git history and dependency reports. See [audit](INDEPENDENT_AUDIT.md) and [tests](TEST_REPORT.md).

|Risk|Disposition and evidence|
|---|---|
|Critical callback injection and OAuth state fallback|Fixed in routes_channel.py and youtube.py. Static output, retained flow, mandatory single-use state and ten-minute expiry. Rejection and refresh tests use invalid state and a mocked refresh. Real consent pending.|
|Critical SPA path and cross-origin side effects|Restricted resolved files, trusted hosts, origin checks, framing and script policy. TestClient checks foreign origins and host rejection. CORS alone was insufficient. No LAN deployment supported.|
|High publishing authorization|Approval stays mandatory despite stored preferences. Re-preparation clears approval. Current QA, reviewed file hash, project time, real channel, OAuth scope and API account ID are checked. Upload claim is conditional. Tests cover changed files, re-preparation and missing real channel. No live upload.|
|High backup and token exposure|Fernet keys automatically wrapped with user-scoped Windows DPAPI. Legacy key test decrypts before and after reopening. Protect earlier copies of plaintext keys. Same-user malware remains a risk. OAuth callback URLs excluded from launcher access logs.|
|High untrusted media|SVG uploads disabled. Image verification, format limits, upload limits, restricted FFmpeg demuxers and first-stream decode checks added. Unknown license is the default. Partial decoding cannot guarantee whole-file safety. Multipart spooling can consume disk before validation.|
|High shutdown and shell input|Stop helper checks process, exact command, workspace and listener. SAPI receives text and path through environment variables. Foreign port test via repeated launch, no unrelated process killed.|
|High vulnerable dependencies|Pillow, python-multipart, FastAPI, Starlette and inherited library fixes applied in the project environment. Clean 83-package pip-audit and npm audit found no known vulnerabilities. Recheck on upgrades. Earlier environment inherited unrelated Jupyter and PDF packages with advisories. Global packages left alone.|
|Medium local access|Loopback is a single-user trust boundary. There is no user authentication against other local processes. Avoid shared hosts, proxies or remote exposure. Some endpoints still return local file details in errors.|
|Medium external input|News, reference extracts and user notes are untrusted. Sanitization and structured drafts reduce risks. No LLM tool execution or approval authority. Review all source material manually.|
|Medium irreversible uploads|A failed or uncertain remote insert locks repeat attempts. Reconcile manually. File changes concurrent with an upload and independent thumbnail failures still need stronger handling.|

SQLite queries reviewed use bound values and controlled dynamic identifiers in scene editing. This review was targeted. It is not a formal penetration test. Backup archives and analytics remain sensitive. No code may be assumed safe solely from the scanner result.

## Git and licenses

History scanner checks reachable Git objects for common secret formats and sensitive names. Manual review identified synthetic redaction strings in tests. No live credentials identified. Pattern checks cannot rule out every secret. The repository excludes local databases, renders, vaults, user files, caches and weights. Demo screenshots use only the labeled fixture.

No project license added. React and Vite use MIT terms, TypeScript uses Apache-2.0, and FFmpeg redistribution depends on the selected build and codecs. Dependencies install separately. Review Edge service use, font rights, model terms and each asset's original license before publication. This is a partial review, not commercial clearance.
