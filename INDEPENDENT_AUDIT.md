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
