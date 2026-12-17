# AI YouTube Studio — User Manual

## Launching & Stopping
- **First-time install**: Double-click `setup.bat`
- **Launch studio**: Double-click `start.bat` (opens `http://127.0.0.1:8765`)
- **Stop studio**: Double-click `stop.bat`

## Interface Controls
- **Language Toggle (`EN` / `العربية`)**: Switches cleanly between English LTR and Arabic RTL.
- **Theme Toggle (Sun / Moon)**: Dark-mode-first with optional light mode.
- **Emergency Stop / Resume**: Immediately halts or resumes all background automation jobs from any page.

## End-to-End Creator Workflow
1. **Connect Channel (Settings)**: Upload Google OAuth `client_secret.json` → Authorize → Sync Channel (and optionally import YouTube Studio CSV for CTR/Impressions). Or try the clearly-labeled **Load Labeled Sample Demo** first.
2. **Audit Channel (Channel Audit)**: Review Observed Facts vs Hypotheses, Branding Score, Upload Consistency, and Category Verdicts.
3. **Plan Content (Content Strategy & Calendar)**: Generate TF-IDF clusters and 12-factor Opportunity Scores → Approve, Reject, or Queue Batch Production → Generate Weekly/Monthly Calendar.
4. **Produce Videos (Video Studio & Thumbnail Studio)**:
   - Run full end-to-end production OR step-by-step (Research → Script → Scenes → Voice → Render → QA).
   - Edit individual scenes and re-render only changed scenes.
   - Extract standalone 9:16 Vertical Shorts from any long-form project.
   - Generate 6 thumbnail styles (English or Arabic RTL) at 1280×720.
5. **Manage Assets (Asset Library)**: Upload gameplay, B-roll, music, and branding assets with SHA-256 deduplication and license verification.
6. **Review QA & Publish**: Verify Automated QA passes → Prepare Publishing Package → Explicitly Approve → Upload/Schedule via YouTube API.
7. **Continuous Learning (Performance Learning)**: Evaluate 24h/7d/30d video snapshots against peer baselines to evolve your strategy over time.
