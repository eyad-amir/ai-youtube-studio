# Automation, Scheduling & Background Execution Guide

## Important Local Execution Reality
AI YouTube Studio runs **100% locally on your Windows laptop** with no paid cloud servers.
- Scheduled **Daily / Weekly / Monthly** workflows run via APScheduler inside the local FastAPI backend.
- Your laptop and AI YouTube Studio must be running for scheduled tasks to fire at their cron times.
- If the laptop was turned off or crashed mid-render, **Crash Recovery** automatically detects any interrupted `running` jobs on next launch and resumes them from their last saved checkpoint (`research` → `script` → `scenes` → `voice` → `render`).

## Operating Modes
1. **Manual Mode**: You trigger every stage directly in Video Studio.
2. **Semi-Automatic Mode (Default)**: Research, scripting, scene planning, voice, rendering, and QA run automatically for approved ideas; publishing remains locked behind explicit approval.
3. **Autonomous Mode**: Runs pre-approved scheduled workflows within configurable daily video limits (`max_daily_videos`), while keeping explicit publishing approval enabled unless you deliberately change it in Settings.

## Optional: Auto-Start at Windows Login (Task Scheduler)
1. Open **Windows Task Scheduler** → **Create Basic Task** (`AI YouTube Studio`).
2. Trigger: **When I log on**.
3. Action: **Start a program** → Browse to `start.bat` inside your project folder.
4. Use **Automation Center → Emergency Stop** anytime to immediately pause all queued jobs.
