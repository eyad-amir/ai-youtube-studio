"""Persistent Background Job Queue, Crash Recovery, Batch Production, and APScheduler."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
import threading
import uuid
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import settings
from app.core.events import event_bus
from app.database import Database, utc_now_iso
from app.services.audit_service import AuditService
from app.services.calendar_service import CalendarService
from app.services.competitor_service import CompetitorService
from app.services.learning_service import LearningService
from app.services.production_service import ProductionService
from app.services.strategy_service import StrategyService

DEFAULT_SCHEDULES = [
    (
        "sched_daily_sync",
        "Daily Analytics, Trends & Recommendations",
        "daily",
        "0 9 * * *",
        "daily_automation",
    ),
    (
        "sched_weekly_review",
        "Weekly Performance Report & Calendar Refresh",
        "weekly",
        "0 10 * * 1",
        "weekly_automation",
    ),
    (
        "sched_monthly_audit",
        "Monthly Comprehensive Channel Audit",
        "monthly",
        "0 11 1 * *",
        "monthly_automation",
    ),
]


class AutomationService:
    def __init__(self, database: Database):
        self.db = database
        self.production = ProductionService(database)
        self.audit = AuditService(database)
        self.strategy = StrategyService(database)
        self.calendar = CalendarService(database)
        self.competitors = CompetitorService(database)
        self.learning = LearningService(database)

        self._stop_event = threading.Event()
        self._worker_thread: threading.Thread | None = None
        self._scheduler: BackgroundScheduler | None = None

    def initialize(self, start_worker: bool = True) -> None:
        """Initializes schedules, recovers crashed jobs from SQLite, and starts worker + scheduler."""
        for sid, name, cadence, cron_expr, wf in DEFAULT_SCHEDULES:
            self.db.execute(
                """
                INSERT OR IGNORE INTO automation_schedules (id, name, cadence, cron_expr, workflow_type, enabled)
                VALUES (?, ?, ?, ?, ?, 1)
                """,
                (sid, name, cadence, cron_expr, wf),
            )
        if self.db.get_setting("automation_paused") is None:
            self.db.set_setting("automation_paused", False)
        if self.db.get_setting("emergency_stopped") is None:
            self.db.set_setting("emergency_stopped", False)
        if self.db.get_setting("automation_mode") is None:
            self.db.set_setting("automation_mode", settings.automation_mode)

        # Crash Recovery: requeue any jobs left in 'running' state after an abrupt power loss / restart
        self.recover_interrupted_jobs()

        if start_worker:
            self.start_background_services()

    def recover_interrupted_jobs(self) -> int:
        crashed = self.db.fetch_all(
            "SELECT id, checkpoint_stage FROM jobs WHERE status = 'running'"
        )
        for j in crashed:
            self.db.execute(
                "UPDATE jobs SET status = 'queued', error_message = 'Recovered after restart from checkpoint', updated_at = ? WHERE id = ?",
                (utc_now_iso(), j["id"]),
            )
            self.log_job(
                j["id"],
                "WARNING",
                f"Crash recovery: requeued job from checkpoint '{j['checkpoint_stage'] or 'start'}'.",
            )
        return len(crashed)

    def start_background_services(self) -> None:
        if self._worker_thread is None or not self._worker_thread.is_alive():
            self._stop_event.clear()
            self._worker_thread = threading.Thread(
                target=self._worker_loop, name="studio-job-worker", daemon=True
            )
            self._worker_thread.start()

        if self._scheduler is None:
            self._scheduler = BackgroundScheduler(daemon=True)
            for s in self.list_schedules():
                if s["enabled"]:
                    try:
                        self._scheduler.add_job(
                            self.trigger_schedule_now,
                            CronTrigger.from_crontab(s["cron_expr"]),
                            args=[s["id"]],
                            id=s["id"],
                            replace_existing=True,
                        )
                    except Exception:
                        pass
            self._scheduler.start()

    def shutdown(self) -> None:
        self._stop_event.set()
        if self._scheduler:
            try:
                self._scheduler.shutdown(wait=False)
            except Exception:
                pass
            self._scheduler = None

    def log_job(self, job_id: str, level: str, message: str) -> None:
        self.db.execute(
            "INSERT INTO job_logs (job_id, level, message, created_at) VALUES (?, ?, ?, ?)",
            (job_id, level, message, utc_now_iso()),
        )

    def enqueue_job(
        self,
        job_type: str,
        payload: dict[str, Any] | None = None,
        project_id: str | None = None,
        priority: int = 5,
    ) -> dict[str, Any]:
        job_id = f"job_{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO jobs (id, job_type, project_id, payload_json, status, priority, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'queued', ?, ?, ?)
            """,
            (
                job_id,
                job_type,
                project_id,
                json.dumps(payload or {}, ensure_ascii=False),
                int(priority),
                now,
                now,
            ),
        )
        self.log_job(job_id, "INFO", f"Queued job '{job_type}' (priority={priority}).")
        return self.get_job(job_id)

    def enqueue_batch_projects(
        self,
        recommendation_ids: list[int],
        language: str = "en",
        voice_provider: str = "auto",
    ) -> list[dict[str, Any]]:
        """Queues multiple recommended video ideas for sequential, crash-safe production."""
        created_jobs: list[dict[str, Any]] = []
        for idx, rec_id in enumerate(recommendation_ids):
            rec = self.db.fetch_one(
                "SELECT * FROM content_recommendations WHERE id = ?", (rec_id,)
            )
            if not rec or rec["status"] != "approved":
                continue
            proj = self.production.create_project(
                topic=rec["title"],
                title=rec["title"],
                category=rec["category"],
                template=rec.get("recommended_template", "educational_documentary"),
                format_type=rec.get("recommended_format", "long_form"),
                language=language,
                channel_id=rec["channel_id"],
                recommendation_id=rec_id,
            )
            self.db.execute(
                "UPDATE content_recommendations SET status = 'in_production', updated_at = ? WHERE id = ?",
                (utc_now_iso(), rec_id),
            )
            job = self.enqueue_job(
                job_type="produce_video",
                project_id=proj["id"],
                payload={"project_id": proj["id"], "voice_provider": voice_provider},
                priority=max(1, 10 - idx),
            )
            created_jobs.append(job)
        return created_jobs

    def get_job(self, job_id: str) -> dict[str, Any]:
        row = self.db.fetch_one("SELECT * FROM jobs WHERE id = ?", (job_id,))
        if not row:
            raise ValueError(f"Job not found: {job_id}")
        row["payload"] = json.loads(row.get("payload_json") or "{}")
        row["checkpoint"] = json.loads(row.get("checkpoint_json") or "{}")
        row["logs"] = self.db.fetch_all(
            "SELECT * FROM job_logs WHERE job_id = ? ORDER BY id DESC LIMIT 40",
            (job_id,),
        )
        return row

    def list_jobs(
        self, status: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        if status and status != "all":
            rows = self.db.fetch_all(
                "SELECT * FROM jobs WHERE status = ? ORDER BY priority DESC, created_at ASC LIMIT ?",
                (status, limit),
            )
        else:
            rows = self.db.fetch_all(
                "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            )
        for r in rows:
            r["payload"] = json.loads(r.get("payload_json") or "{}")
        return rows

    def update_job_control(
        self, job_id: str, action: str, priority: int | None = None
    ) -> dict[str, Any]:
        now = utc_now_iso()
        if action == "pause":
            self.db.execute(
                "UPDATE jobs SET status = 'paused', updated_at = ? WHERE id = ? AND status IN ('queued','running')",
                (now, job_id),
            )
            self.log_job(job_id, "INFO", "Job paused by user.")
        elif action == "resume":
            self.db.execute(
                "UPDATE jobs SET status = 'queued', updated_at = ? WHERE id = ? AND status IN ('paused','failed')",
                (now, job_id),
            )
            self.log_job(job_id, "INFO", "Job resumed by user.")
        elif action == "cancel":
            self.db.execute(
                "UPDATE jobs SET status = 'canceled', finished_at = ?, updated_at = ? WHERE id = ?",
                (now, now, job_id),
            )
            self.log_job(job_id, "WARNING", "Job canceled by user.")
        elif action == "reprioritize" and priority is not None:
            self.db.execute(
                "UPDATE jobs SET priority = ?, updated_at = ? WHERE id = ?",
                (int(priority), now, job_id),
            )
            self.log_job(job_id, "INFO", f"Job priority updated to {priority}.")
        return self.get_job(job_id)

    def set_global_control(
        self, action: str, mode: str | None = None
    ) -> dict[str, Any]:
        if action == "pause":
            self.db.set_setting("automation_paused", True)
        elif action == "resume":
            self.db.set_setting("automation_paused", False)
            self.db.set_setting("emergency_stopped", False)
        elif action == "emergency_stop":
            self.db.set_setting("automation_paused", True)
            self.db.set_setting("emergency_stopped", True)
            self.db.execute(
                "UPDATE jobs SET status = 'paused', updated_at = ? WHERE status IN ('queued','running')",
                (utc_now_iso(),),
            )
        if mode in ("manual", "semi_automatic", "autonomous"):
            self.db.set_setting("automation_mode", mode)
        return self.get_status()

    def list_schedules(self) -> list[dict[str, Any]]:
        rows = self.db.fetch_all("SELECT * FROM automation_schedules ORDER BY cadence")
        for r in rows:
            r["enabled"] = bool(r["enabled"])
        return rows

    def toggle_schedule(self, schedule_id: str, enabled: bool) -> dict[str, Any]:
        self.db.execute(
            "UPDATE automation_schedules SET enabled = ? WHERE id = ?",
            (1 if enabled else 0, schedule_id),
        )
        row = self.db.fetch_one(
            "SELECT * FROM automation_schedules WHERE id = ?", (schedule_id,)
        )
        if not row:
            raise ValueError("Schedule not found.")
        if self._scheduler:
            if enabled:
                self._scheduler.add_job(
                    self.trigger_schedule_now,
                    CronTrigger.from_crontab(row["cron_expr"]),
                    args=[schedule_id],
                    id=schedule_id,
                    replace_existing=True,
                )
            elif self._scheduler.get_job(schedule_id):
                self._scheduler.remove_job(schedule_id)
        row["enabled"] = bool(row["enabled"])
        return row

    def trigger_schedule_now(self, schedule_id: str) -> dict[str, Any]:
        row = self.db.fetch_one(
            "SELECT * FROM automation_schedules WHERE id = ?", (schedule_id,)
        )
        if not row:
            raise ValueError("Schedule not found.")
        job = self.enqueue_job(
            job_type=row["workflow_type"],
            payload={"schedule_id": schedule_id},
            priority=7,
        )
        self.db.execute(
            "UPDATE automation_schedules SET last_run_at = ?, last_status = 'queued' WHERE id = ?",
            (utc_now_iso(), schedule_id),
        )
        return job

    def get_status(self) -> dict[str, Any]:
        counts = {
            r["status"]: r["cnt"]
            for r in self.db.fetch_all(
                "SELECT status, COUNT(*) as cnt FROM jobs GROUP BY status"
            )
        }
        return {
            "mode": self.db.get_setting("automation_mode", settings.automation_mode),
            "paused": bool(self.db.get_setting("automation_paused", False)),
            "emergency_stopped": bool(self.db.get_setting("emergency_stopped", False)),
            "require_publish_approval": True,
            "max_daily_videos": int(
                self.db.get_setting("max_daily_videos", settings.max_daily_videos)
            ),
            "worker_alive": bool(
                self._worker_thread and self._worker_thread.is_alive()
            ),
            "job_counts": counts,
            "local_execution_notice": "Local scheduled automation runs while this Windows laptop and AI YouTube Studio are powered on. Interrupted jobs resume at checkpoints. Missed schedule times are not replayed.",
        }

    def _checkpoint(self, job_id: str, stage: str, progress: float) -> None:
        self.db.execute(
            "UPDATE jobs SET checkpoint_stage = ?, progress_pct = ?, updated_at = ? WHERE id = ?",
            (stage, progress, utc_now_iso(), job_id),
        )
        if self.get_job(job_id)["status"] != "running":
            raise InterruptedError("Job stopped at checkpoint")
        self.log_job(job_id, "INFO", f"Checkpoint reached: {stage} ({progress:.0f}%)")

    def execute_job_now(self, job_id: str) -> dict[str, Any]:
        """Executes a single job with stage checkpointing so crash recovery skips completed stages."""
        job = self.get_job(job_id)
        if self.db.get_setting("automation_paused", False) or self.db.get_setting(
            "emergency_stopped", False
        ):
            return job
        now = utc_now_iso()
        with self.db.session() as conn:
            claimed = conn.execute(
                "UPDATE jobs SET status='running', attempts=attempts+1, started_at=COALESCE(started_at,?), updated_at=? WHERE id=? AND status='queued'",
                (now, now, job_id),
            )
            if claimed.rowcount != 1:
                return job
        jtype = job["job_type"]
        payload = job["payload"]
        last_cp = job.get("checkpoint_stage") or ""

        try:
            if jtype == "produce_video":
                pid = payload.get("project_id") or job.get("project_id")
                vprov = payload.get("voice_provider", "auto")
                stages = ["research", "script", "scenes", "voice", "render"]
                start_idx = (stages.index(last_cp) + 1) if last_cp in stages else 0

                if start_idx <= 0:
                    self.production.step_research(pid)
                    self._checkpoint(job_id, "research", 20.0)
                if start_idx <= 1:
                    self.production.step_generate_script(pid)
                    self._checkpoint(job_id, "script", 40.0)
                if start_idx <= 2:
                    self.production.step_plan_scenes(pid)
                    self._checkpoint(job_id, "scenes", 55.0)
                if start_idx <= 3:
                    self.production.step_generate_voice(pid, provider=vprov)
                    self._checkpoint(job_id, "voice", 75.0)
                if start_idx <= 4:
                    self.production.step_render_video(pid)
                    self._checkpoint(job_id, "render", 100.0)

            elif jtype == "daily_automation":
                self._checkpoint(job_id, "trends", 35.0)
                self.competitors.discover_trends()

                self._checkpoint(job_id, "recommendations", 75.0)
                self.strategy.generate_recommendations()

                self._checkpoint(job_id, "done", 100.0)

            elif jtype == "weekly_automation":
                self._checkpoint(job_id, "learning", 40.0)
                self.learning.run_cycle()

                self._checkpoint(job_id, "calendar", 85.0)
                self.calendar.generate_calendar(horizon_days=14)

                self._checkpoint(job_id, "done", 100.0)

            elif jtype == "monthly_automation":
                self._checkpoint(job_id, "audit", 60.0)
                self.audit.run_audit()

                self._checkpoint(job_id, "done", 100.0)

            else:
                raise ValueError(f"Unknown job type: {jtype}")

            self.db.execute(
                "UPDATE jobs SET status = 'completed', progress_pct = 100.0, finished_at = ?, updated_at = ?, error_message='' WHERE id = ? AND status='running'",
                (utc_now_iso(), utc_now_iso(), job_id),
            )
            if payload.get("schedule_id"):
                self.db.execute(
                    "UPDATE automation_schedules SET last_status = 'completed' WHERE id = ?",
                    (payload["schedule_id"],),
                )
            self.log_job(job_id, "INFO", "Job completed successfully.")
            event_bus.emit("job.completed", {"job_id": job_id, "job_type": jtype})
        except Exception as exc:
            if self.get_job(job_id)["status"] != "running":
                return self.get_job(job_id)
            row = self.db.fetch_one(
                "SELECT attempts, max_attempts FROM jobs WHERE id = ?", (job_id,)
            )
            can_retry = row and row["attempts"] < row["max_attempts"]
            next_status = "queued" if can_retry else "failed"
            if can_retry:
                retry_at = datetime.now(timezone.utc) + timedelta(
                    seconds=min(300, 5 * 2 ** min(row["attempts"], 6))
                )
                self.db.execute(
                    "UPDATE jobs SET checkpoint_json=json_set(checkpoint_json,'$.retry_at',?) WHERE id=?",
                    (retry_at.isoformat(), job_id),
                )
            self.db.execute(
                "UPDATE jobs SET status = ?, error_message = ?, updated_at = ? WHERE id = ?",
                (next_status, str(exc), utc_now_iso(), job_id),
            )
            self.log_job(job_id, "ERROR", f"Job error ({next_status}): {exc}")
        return self.get_job(job_id)

    def _worker_loop(self) -> None:
        """Sequential single-threaded worker ensuring heavy video/AI tasks never overlap on 4 GB VRAM."""
        while not self._stop_event.is_set():
            try:
                paused = bool(self.db.get_setting("automation_paused", False))
                stopped = bool(self.db.get_setting("emergency_stopped", False))
                if not paused and not stopped:
                    nxt = self.db.fetch_one(
                        "SELECT id FROM jobs WHERE status = 'queued' AND COALESCE(json_extract(checkpoint_json,'$.retry_at'),'') <= ? ORDER BY priority DESC, created_at ASC LIMIT 1",
                        (utc_now_iso(),),
                    )
                    if nxt:
                        self.execute_job_now(nxt["id"])
                        continue
            except Exception:
                logging.exception("Queue iteration failed")
            self._stop_event.wait(2.0)
