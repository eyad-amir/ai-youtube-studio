# AI YouTube Studio

[![Studio checks](https://github.com/eyad-amir/ai-youtube-studio/actions/workflows/studio.yml/badge.svg)](https://github.com/eyad-amir/ai-youtube-studio/actions/workflows/studio.yml)

A single-user Windows workspace for reviewing channel history, planning topics and rendering narrated drafts. Requires no development agent or paid API. Real Google account access and publishing still need owner acceptance testing.

![Dashboard with sample analytics](docs/screenshots/dashboard.png)

## Install and start

Tested with Windows, 64-bit Python 3.13, npm, Node.js and Edge. Use a writable folder and allow space for Python, the dashboard build and video intermediates. CPU encoding works. FFmpeg is available through imageio-ffmpeg. Put FFprobe on PATH for independent stream durations.

```bat
setup.bat
start.bat
```

Open http://127.0.0.1:8765 and stop with `stop.bat` after active work completes. The first setup uses the internet. Use one backend and one Windows account. For large projects set AIYT_PROJECTS_DIR and AIYT_ASSETS_DIR in .env to writable absolute folders on E before first launch. Saved settings take precedence. No files are migrated. Relative paths resolve at the repository root. Check for an older backend/data database before upgrading. See [troubleshooting](TROUBLESHOOTING.md).

## First production

1. Check the resource panel, storage folder and speech provider. Try the labeled sample or import a Studio table CSV. [Google setup](GOOGLE_OAUTH_SETUP.md) describes read-only sync.
2. Open Channel Audit and Strategy. Inspect sample size, daily views and subscriber conversion. These are associations. Regenerate old recommendations after upgrading.
3. Approve a topic before queuing production. Select narration language and review jobs in Automation Center. Scheduled tasks require the app to stay open. See [automation](docs/AUTOMATION_GUIDE.md).
4. For editorial control start in Video Studio. Add source notes, review the draft, plan scenes, check licenses and choose a voice. Render, review captions, select a thumbnail and check QA. Automatic publishing stays disabled.
5. Read [the workflow guide](USER_GUIDE.md) before any upload. The project needs a synchronized channel, a matching signed-in account, upload scope, QA and a fresh explicit approval.

![First launch](docs/screenshots/setup.png)

## What runs locally

React and FastAPI share one origin. SQLite stores history, project metadata, encrypted credentials and job checkpoints. Pillow, Matplotlib and FFmpeg produce media. See the [architecture diagram](ARCHITECTURE.md). Local Windows speech, manual audio and templates can work offline. Edge TTS sends narration to Microsoft. Online research, trends and YouTube use external services. Quotas, voice availability and licensing vary. [Ollama](MODEL_INSTALLATION.md) is optional.

## Safety and limitations

Keep the listener on loopback. Anyone with local process access can call the API. Keep data, backups, .env and exported projects private. Review all scripts, licenses and disclosures. A technical QA pass cannot verify editorial quality. Read [security](SECURITY_AUDIT.md), [limitations](KNOWN_ISSUES.md) and [verification](FEATURE_MATRIX.md).

## Development

Build the frontend first. From the repository root run `.venv\Scripts\python -m pytest backend/tests -q`. See [contributing](CONTRIBUTING.md), [test report](TEST_REPORT.md) and [roadmap](ROADMAP.md).

## License

Source code in this repository is released under the [MIT License](LICENSE). Third-party packages and runtime binaries fetched during setup (such as FFmpeg via `imageio-ffmpeg` and `edge-tts`) remain under their respective upstream licenses.
