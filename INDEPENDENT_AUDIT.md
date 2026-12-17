# Independent review of cd2cf7f

|Priority and file|How to check and impact|Repair and evidence to collect|
|---|---|---|
|Critical • routes_channel.py, providers/youtube.py|Callback interpolates error HTML and accepts missing flow state. Untrusted input reaches the studio origin and account binding.|Static response and single-use expiring state. Exercise rejected callbacks.|
|Critical • main.py|SPA fallback joins arbitrary paths and CORS alone permits side effects from cross-site forms.|Serve only index and mounted assets. Reject foreign hosts and origins.|
|High • publishing_service.py|Prepare again after approving or set approval off. Earlier consent can authorize a different package.|Require approval on every revision and reserve each upload once.|
|High • core/security.py|Copying data with the key permits token recovery.|Protect local keys with Windows DPAPI and test reopening.|
|High • stop.bat|Any process listening on 8765 is a target.|Check executable and arguments before stopping.|
|High • providers/research.py, tts.py, qa_service.py|Offline placeholder manifest and generated tones can satisfy technical checks.|Reject draft evidence and failed speech.|
|High • providers/youtube.py|Reload expired credentials. Stored expiry ignored.|Restore expiry and test refresh without network.|
|Medium • strategy_service.py|Review constant scoring priors and small cohorts. Ranking can imply unsupported certainty.|Report measured rates, missing values and cohort size.|
|Medium • providers/llm.py|Missing requested model selects arbitrary installed weights. Memory use unbounded.|Require selected model.|
|Low • frontend/tsconfig.tsbuildinfo|Run build and inspect Git noise.|Untrack generated cache.|
|Enhancement • services/shorts_service.py|Inspect extracted clip for standalone meaning.|Review hook and editorial continuity manually.|

See TEST_REPORT and SECURITY_AUDIT for disposition. Source inspection alone does not establish runtime behavior.

## Resolution

Critical and high items have targeted fixes in 1cb2628. See SECURITY_AUDIT.md and TEST_REPORT.md for reproduction and remaining gaps. The scheduler swallowed task failures, which could leave failed work marked complete. Daily, weekly and monthly errors now enter the queue retry path. The queue failure test uses a missing active channel. Voice failures now stop processing. Template-only charts no longer insert fixed scores. A missing model triggers templates. Existing saved drafts are unchanged.

|Priority and file|Check and impact|Disposition|
|---|---|---|
|High • video_renderer.py|Compare final SRT cue to embedded track. Shortest-stream mux removed the final sentence.|Fixed by removing truncation. Regression test checks caption duration with FFprobe.|
|High • core/hardware.py|List encoders then request actual NVENC. Driver cannot satisfy bundled API.|Cached test encode and CPU selection verified. Driver support unresolved.|
|High • competitor_service.py|Disconnect the network. Previously local guide ideas appeared as trend signals.|Removed fabricated trend rows and percentages. Offline fixture passes.|
|Medium • providers/youtube.py|CSV without ID, duration or date. Old code inferred duration and date.|Stable ID and missing metadata handling tested. Full period reconciliation pending.|
|Medium • services/learning_service.py|Review a mature video. Previous age buckets implied historical readings.|Cycle uses observed ages. Exact milestone scheduling pending.|
|Medium • services/strategy_service.py|Inspect a recommendation before and after regeneration.|Removed constant priors from the active score. Only supported factors are weighted. Duplicate matching remains lexical.|
|Low • tsconfig.tsbuildinfo|Run a dashboard build.|Cache untracked and ignored.|

Tests deliberately use fake credentials, a labeled sample, simulated crashes and mocked provider responses. These are isolated from user data. Production template content still requires editorial review. See ROADMAP.md for open work.

## Thumbnail follow-up

High priority in services/thumbnail_service.py. Style input was interpolated into output paths and repeated renders reused names. The service now accepts registered styles only and generates a separate identifier per batch. The Arabic variant test checks rejection and output preservation. At 320-pixel preview size the generic data badge made an unsupported implication for fiction. Story projects now request cinematic, character and minimalist treatments. Headline fitting uses measured width.
