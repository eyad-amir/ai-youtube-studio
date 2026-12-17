# Verification report

Local Windows run on 17 December 2026. Isolated checkout, clean Python 3.13 environment, FFprobe on PATH, independent test data. No owner channel activity.

- **26 tests passed, zero failed in 45.22 s.** Backend statement coverage 72% (3,858 statements, 1,080 missed). YouTube provider 72%, publishing 65%, strategy 81%. One Starlette TestClient deprecation warning.
- Clean setup.bat completed. start.bat returned a healthy listener on 127.0.0.1:8765, the second launch exited 1 and stop.bat exited 0. The browser-opening command was invoked. Edge smoke used a separate random loopback port.
- Production TypeScript and Vite build passed. Large JavaScript bundle warning remains. Targeted Ruff F401/F821/F841 and formatting checks on tools and boundary tests passed.
- Playwright on Edge opened all twelve pages, seeded labeled demonstration history, created a backup, reran the audit, filtered Shorts, expanded score details, paused and resumed the worker, switched theme and direction, captured a 390-pixel mobile viewport and verified persisted data after a server restart. No captured page or console errors or HTTP error responses. This does not exhaust dialogs, controls or broken connection scenarios.
- Real tests included a YouTube public feed, news headlines, SAPI, Edge TTS, FFmpeg, SQLite and credential wrapping. Mocked tests covered expired token refresh, unavailable Analytics, playlist pagination, malformed Ollama output and RSS caching. Synthetic data drives scoring and calendar checks. No approved account or live upload.
- Regression work addressed a missing-ID CSV exception, arbitrary score constants, invalid callback state, unreported job failures, failed speech, changed approval packages and subtitle truncation. Queue crash recovery uses a simulated running row. The browser test also terminated a test backend and restarted it.
- npm audit and pip-audit of the clean installed package list reported no known advisories. See SECURITY_AUDIT.md for scope. CI results are recorded separately.

## Render review

Original showcase sampled at five-second intervals. FFprobe showed 1920×1080 H.264 at 47.63 s, AAC at 47.62 s and a subtitle stream ending at 44.56 s. Repeated slide text, camera instructions left on screen and a fixed four-number chart undermine the 100% technical score. FFmpeg peak was −21.3 dB. The replacement demos used original scripts, dedicated diagrams or original illustrated landscapes and external TTS. The revised mux preserved each final caption. Review included sampled frames, opening audio excerpts and level measurements. The first six seconds of the old showcase contained tones without speech. The new English openings were clear with long pauses. The Salma voice used formal pronunciation in places despite colloquial Egyptian text. No human listening panel or native-speaker signoff.

|Demo|Output|Audio / caption end|Editorial review|
|---|---|---|---|
|Memory|1920×1080, 5.72 MiB|38.21 / 38.15 s|Egyptian comparison of two desktop RTX 3060 variants based on NVIDIA specifications. Units and source visible. Diagram pacing is slow and the purchase checklist could be more specific.|
|Beacon|1920×1080, 4.32 MiB|28.42 / 28.37 s|Original fictional game story. Different tower lights support the plot. Repeated framing and limited character animation. No third-party gameplay.|
|Short|1080×1920, 3.31 MiB|20.47 / 20.42 s|Readable stacked specifications. Timed selectable captions, no kinetic words. Some subtitle chunks need better line breaks.|

Each delivery includes final_video.mp4, metadata.json, sources.json, script.txt, subtitles.srt, quality_report.json and thumbnails. The task-specific exports stay outside Git. Reproduce variants using tools/demos.py with a new destination and working online voices.
