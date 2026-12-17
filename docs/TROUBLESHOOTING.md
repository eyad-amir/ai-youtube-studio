# Troubleshooting & User Manual

## Common Issues & Fixes

### 1. Low Disk Space Warning on `C:`
- **Cause**: Rendering 1080p videos requires temporary workspace; the studio blocks renders if free disk space drops below `min_free_disk_gb` (default 2 GB).
- **Fix**: Open **Settings → Laptop Resource Profile & Storage Configuration**, set **Projects Storage Directory** to a larger drive (e.g. `E:\AIYouTubeStudio\projects`), and click **Save Storage & Model Settings**.

### 2. Edge TTS Offline or Rate Limited
- **Cause**: Microsoft Edge TTS requires internet access.
- **Fix**: The studio automatically falls back to offline **Windows SAPI**. For authentic Egyptian Arabic offline, record and upload your voiceover in **Video Studio → Replace with Manual Recording**.

### 3. Impressions & CTR Show `—` or `CSV Needed`
- **Cause**: Official YouTube Analytics API does not expose video-level Impressions/CTR for all channels.
- **Fix**: Export `Table data.csv` from YouTube Studio → Analytics → Advanced Mode and upload it under **Settings → Import YouTube Studio CSV**.

### 4. Port 8765 Already in Use
- Run `stop.bat` to stop any running backend instance cleanly, then launch `start.bat`.

## Quick User Workflow
1. Run `start.bat` (opens `http://127.0.0.1:8765`).
2. Connect your real channel in **Settings** (Google OAuth or Studio CSV) — or click **Load Labeled Sample Demo** on the Dashboard to explore first.
3. Review **Channel Audit** to see Observed Facts vs Hypotheses and Category Verdicts.
4. Open **Content Strategy** → Generate Recommendations → Approve or Queue Batch Production.
5. Refine scripts, scenes, voiceovers, thumbnails (EN/AR), and extracted 9:16 Shorts inside **Video Studio** & **Thumbnail Studio**.
6. Verify **Automated QA**, prepare your **Publishing Package**, explicitly **Approve**, and upload via official YouTube API.
7. Run **Performance Learning** cycles at 24h / 7d / 30d to continuously improve future recommendations.
