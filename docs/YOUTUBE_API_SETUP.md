# YouTube API Quota & Data Availability Reference

## Supported Official APIs
1. **YouTube Data API v3** (`youtube.readonly`, optional `youtube.upload`)
   - Channel profile, branding, subscriber count, total views, uploads playlist, video metadata, duration, tags, likes, comments.
   - Free tier daily quota: **10,000 units/day** (syncing 50 videos consumes ~5 units; uploading 1 video consumes ~1,600 units).
2. **YouTube Analytics API v2** (`yt-analytics.readonly`)
   - Watch time (`estimatedMinutesWatched`), average view duration, average percentage viewed, subscribers gained/lost.
3. **YouTube Studio CSV Import (Fallback & Enrichment)**
   - Unlocks video-level **Impressions**, **Impressions CTR %**, **Returning Viewers**, **New Viewers**, and **Estimated Revenue** when not exposed by API v2.
   - AI YouTube Studio never fabricates missing API metrics — every metric records its origin (`youtube_data_api`, `youtube_analytics_api`, `studio_csv`, or `demo_sample`).

## Competitor Data Policy
Competitor analysis uses strictly public metadata (manual entry + public YouTube Atom RSS feeds `https://www.youtube.com/feeds/videos.xml?channel_id=...`, which consume **0 API quota units**). Private competitor analytics are never accessed or fabricated.
