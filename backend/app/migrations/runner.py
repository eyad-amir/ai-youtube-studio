"""Versioned SQLite database migrations."""
from __future__ import annotations

from app.database import Database, utc_now_iso

MIGRATIONS: list[tuple[str, str]] = [
    (
        "001_initial_schema",
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS oauth_credentials (
            provider TEXT PRIMARY KEY,
            encrypted_payload TEXT NOT NULL,
            scopes_json TEXT NOT NULL DEFAULT '[]',
            account_email TEXT,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS channels (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            handle TEXT,
            description TEXT DEFAULT '',
            country TEXT,
            published_at TEXT,
            thumbnail_url TEXT,
            banner_url TEXT,
            subscriber_count INTEGER DEFAULT 0,
            view_count INTEGER DEFAULT 0,
            video_count INTEGER DEFAULT 0,
            is_demo INTEGER NOT NULL DEFAULT 0,
            data_source TEXT NOT NULL DEFAULT 'youtube_api',
            raw_json TEXT DEFAULT '{}',
            last_synced_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS videos (
            id TEXT PRIMARY KEY,
            channel_id TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            published_at TEXT,
            duration_seconds INTEGER DEFAULT 0,
            format TEXT NOT NULL DEFAULT 'long_form',
            category_id TEXT,
            detected_topic TEXT DEFAULT 'Uncategorized',
            cluster_id INTEGER,
            tags_json TEXT DEFAULT '[]',
            thumbnail_url TEXT,
            views INTEGER DEFAULT 0,
            likes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0,
            watch_time_minutes REAL DEFAULT 0.0,
            avg_view_duration_sec REAL DEFAULT 0.0,
            avg_percentage_viewed REAL,
            subscribers_gained INTEGER DEFAULT 0,
            subscribers_lost INTEGER DEFAULT 0,
            impressions INTEGER,
            ctr_percent REAL,
            returning_viewers INTEGER,
            new_viewers INTEGER,
            estimated_revenue REAL,
            transcript_text TEXT,
            traffic_sources_json TEXT DEFAULT '{}',
            demographics_json TEXT DEFAULT '{}',
            geography_json TEXT DEFAULT '{}',
            metric_sources_json TEXT DEFAULT '{}',
            is_demo INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(channel_id) REFERENCES channels(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS channel_audits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            is_demo INTEGER NOT NULL DEFAULT 0,
            summary_json TEXT NOT NULL,
            report_json TEXT NOT NULL,
            FOREIGN KEY(channel_id) REFERENCES channels(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS channel_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT NOT NULL,
            memory_type TEXT NOT NULL,
            key TEXT NOT NULL,
            value_json TEXT NOT NULL,
            notes TEXT DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE(channel_id, memory_type, key)
        );
        """,
    ),
    (
        "002_strategy_competitors_calendar",
        """
        CREATE TABLE IF NOT EXISTS content_recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            recommended_format TEXT NOT NULL DEFAULT 'long_form',
            recommended_duration_sec INTEGER DEFAULT 600,
            recommended_template TEXT DEFAULT 'educational_documentary',
            opportunity_score REAL NOT NULL,
            priority_tier TEXT NOT NULL,
            confidence TEXT NOT NULL,
            score_breakdown_json TEXT NOT NULL,
            supporting_evidence_json TEXT NOT NULL,
            estimated_effort TEXT NOT NULL,
            thumbnail_concept TEXT DEFAULT '',
            opening_hook TEXT DEFAULT '',
            reasoning TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            user_feedback TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS competitors (
            id TEXT PRIMARY KEY,
            channel_id TEXT NOT NULL,
            name TEXT NOT NULL,
            handle TEXT,
            url TEXT,
            subscriber_count INTEGER DEFAULT 0,
            avg_views REAL DEFAULT 0.0,
            upload_freq_per_week REAL DEFAULT 0.0,
            topics_json TEXT DEFAULT '[]',
            notes TEXT DEFAULT '',
            data_source TEXT NOT NULL DEFAULT 'manual_public',
            last_analyzed_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS competitor_videos (
            id TEXT PRIMARY KEY,
            competitor_id TEXT NOT NULL,
            title TEXT NOT NULL,
            published_at TEXT,
            duration_seconds INTEGER DEFAULT 0,
            views INTEGER DEFAULT 0,
            likes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0,
            topic TEXT DEFAULT 'General',
            title_pattern TEXT DEFAULT '',
            thumbnail_style TEXT DEFAULT '',
            url TEXT DEFAULT '',
            FOREIGN KEY(competitor_id) REFERENCES competitors(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS trends (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT NOT NULL,
            topic TEXT NOT NULL,
            source TEXT NOT NULL,
            source_url TEXT DEFAULT '',
            relevance_score REAL DEFAULT 0.5,
            saturation_level TEXT DEFAULT 'medium',
            summary TEXT DEFAULT '',
            detected_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS calendar_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT NOT NULL,
            recommendation_id INTEGER,
            project_id TEXT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            format TEXT NOT NULL DEFAULT 'long_form',
            scheduled_date TEXT NOT NULL,
            goal TEXT NOT NULL DEFAULT 'subscriber_growth',
            series_name TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'planned',
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """,
    ),
    (
        "003_production_assets_thumbnails",
        """
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            channel_id TEXT,
            recommendation_id INTEGER,
            title TEXT NOT NULL,
            topic TEXT NOT NULL,
            category TEXT DEFAULT 'General',
            template TEXT NOT NULL DEFAULT 'educational_documentary',
            format TEXT NOT NULL DEFAULT 'long_form',
            language TEXT NOT NULL DEFAULT 'en',
            resolution TEXT NOT NULL DEFAULT '1920x1080',
            fps INTEGER NOT NULL DEFAULT 30,
            status TEXT NOT NULL DEFAULT 'draft',
            stage TEXT NOT NULL DEFAULT 'created',
            project_dir TEXT NOT NULL,
            research_json TEXT DEFAULT '{}',
            sources_json TEXT DEFAULT '[]',
            script_text TEXT DEFAULT '',
            voice_provider TEXT DEFAULT 'auto',
            voice_name TEXT DEFAULT '',
            audio_path TEXT DEFAULT '',
            subtitle_path TEXT DEFAULT '',
            output_video_path TEXT DEFAULT '',
            selected_thumbnail_id INTEGER,
            seo_metadata_json TEXT DEFAULT '{}',
            qa_report_json TEXT DEFAULT '{}',
            synthetic_disclosure INTEGER NOT NULL DEFAULT 0,
            version INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS project_scenes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            scene_index INTEGER NOT NULL,
            heading TEXT NOT NULL,
            narration TEXT NOT NULL,
            duration_sec REAL NOT NULL DEFAULT 6.0,
            visual_type TEXT NOT NULL DEFAULT 'motion_card',
            visual_prompt TEXT DEFAULT '',
            asset_id TEXT,
            chart_spec_json TEXT DEFAULT '{}',
            on_screen_text TEXT DEFAULT '',
            camera_motion TEXT NOT NULL DEFAULT 'zoom_in',
            transition TEXT NOT NULL DEFAULT 'fade',
            emotional_tone TEXT DEFAULT 'informative',
            sfx TEXT DEFAULT '',
            rendered_clip_path TEXT DEFAULT '',
            updated_at TEXT NOT NULL,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS assets (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            asset_type TEXT NOT NULL,
            category TEXT DEFAULT 'general',
            file_path TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            file_size_bytes INTEGER DEFAULT 0,
            mime_type TEXT DEFAULT '',
            duration_sec REAL,
            width INTEGER,
            height INTEGER,
            tags_json TEXT DEFAULT '[]',
            collection_name TEXT DEFAULT 'default',
            license_type TEXT NOT NULL DEFAULT 'user_owned',
            source_url TEXT DEFAULT '',
            attribution TEXT DEFAULT '',
            license_verified INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS thumbnails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            style TEXT NOT NULL,
            headline TEXT NOT NULL,
            subtext TEXT DEFAULT '',
            language TEXT NOT NULL DEFAULT 'en',
            file_path TEXT NOT NULL,
            config_json TEXT DEFAULT '{}',
            heuristic_score REAL DEFAULT 0.0,
            heuristic_breakdown_json TEXT DEFAULT '{}',
            is_selected INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        """,
    ),
    (
        "004_automation_learning_publishing",
        """
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            job_type TEXT NOT NULL,
            project_id TEXT,
            payload_json TEXT NOT NULL DEFAULT '{}',
            status TEXT NOT NULL DEFAULT 'queued',
            priority INTEGER NOT NULL DEFAULT 5,
            progress_pct REAL NOT NULL DEFAULT 0.0,
            checkpoint_stage TEXT DEFAULT '',
            checkpoint_json TEXT DEFAULT '{}',
            attempts INTEGER NOT NULL DEFAULT 0,
            max_attempts INTEGER NOT NULL DEFAULT 3,
            error_message TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS job_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT NOT NULL,
            level TEXT NOT NULL DEFAULT 'INFO',
            message TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(job_id) REFERENCES jobs(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS automation_schedules (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            cadence TEXT NOT NULL,
            cron_expr TEXT NOT NULL,
            workflow_type TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            last_run_at TEXT,
            next_run_at TEXT,
            last_status TEXT DEFAULT 'idle',
            config_json TEXT DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS performance_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT NOT NULL,
            video_id TEXT NOT NULL,
            project_id TEXT,
            interval_label TEXT NOT NULL,
            views INTEGER DEFAULT 0,
            watch_time_minutes REAL DEFAULT 0.0,
            avg_view_duration_sec REAL DEFAULT 0.0,
            ctr_percent REAL,
            subscribers_gained INTEGER DEFAULT 0,
            likes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0,
            baseline_views REAL DEFAULT 0.0,
            performance_ratio REAL DEFAULT 1.0,
            captured_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS learning_lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT NOT NULL,
            video_id TEXT,
            category TEXT NOT NULL,
            observation TEXT NOT NULL,
            lesson TEXT NOT NULL,
            recommended_action TEXT NOT NULL,
            sample_size INTEGER DEFAULT 1,
            confidence TEXT NOT NULL DEFAULT 'low',
            applied_to_strategy INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS publish_packages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL UNIQUE,
            channel_id TEXT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            tags_json TEXT DEFAULT '[]',
            category_id TEXT DEFAULT '28',
            privacy_status TEXT NOT NULL DEFAULT 'private',
            scheduled_publish_at TEXT,
            synthetic_content_disclosure INTEGER NOT NULL DEFAULT 0,
            approval_status TEXT NOT NULL DEFAULT 'pending_approval',
            approved_at TEXT,
            approved_by TEXT,
            qa_passed INTEGER NOT NULL DEFAULT 0,
            youtube_video_id TEXT,
            upload_status TEXT NOT NULL DEFAULT 'not_uploaded',
            upload_error TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        """,
    ),
]


def run_migrations(database: Database) -> list[str]:
    applied_now: list[str] = []
    with database.session() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL
            );
            """
        )
        existing = {
            row["version"]
            for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
        }
        for version, sql in MIGRATIONS:
            if version in existing:
                continue
            conn.executescript(sql)
            conn.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (version, utc_now_iso()),
            )
            applied_now.append(version)
    return applied_now
