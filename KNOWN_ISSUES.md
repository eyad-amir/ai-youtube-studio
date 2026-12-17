# AI YouTube Studio — Known Issues & Technical Limitations

1. **Low Free Space on `C:` Drive (6.39 GB observed)**:
   - Rendering long 1080p videos or pulling multi-GB Ollama models to `C:` can exhaust space.
   - **Mitigation**: Disk space guard is enabled by default (`min_free_disk_gb = 2.0`), and Settings -> Storage allows configuring `projects_dir` and `assets_dir` on `E:` (296 GB free) or `D:` (34 GB free).
2. **YouTube Impressions & CTR Availability via Official API**:
   - The public YouTube Analytics API v2 does not expose video-level Impressions or Impressions Click-Through Rate (CTR) for all channels.
   - **Mitigation**: The app clearly flags API vs CSV metrics and provides a one-click YouTube Studio CSV importer so Impressions, CTR, and Returning/New Viewer metrics are ingested accurately without fabrication.
3. **Egyptian Arabic Local Offline TTS**:
   - Edge TTS (`ar-EG-SalmaNeural`, `ar-EG-ShakirNeural`) provides natural Egyptian Arabic for free (requires internet, subject to Microsoft service availability).
   - Purely offline Windows SAPI voices typically only ship with English unless Arabic language packs are installed in Windows Settings; Piper Arabic models are Modern Standard Arabic (`ar_JO`).
   - **Mitigation**: All TTS providers are probed and their Egyptian Arabic support/limitations are displayed transparently in Settings; manual voiceover upload is supported for every project.
4. **Local Background Automation Requires Host Machine Running**:
   - Scheduled daily/weekly/monthly jobs execute via APScheduler inside the local backend process. The laptop and AI YouTube Studio backend must be running (optionally via Windows Task Scheduler at login) for scheduled jobs to fire; missed jobs are detected and recoverable upon next startup.
5. **Ollama Not Pre-Installed**:
   - Ollama was not detected on this laptop during initial inspection. All workflows function immediately using the deterministic local engine, and automatically upgrade to local LLM reasoning once Ollama is installed (`ollama pull qwen2.5:3b`).
