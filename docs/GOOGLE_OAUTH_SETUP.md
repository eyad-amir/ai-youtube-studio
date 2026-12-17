# Google OAuth 2.0 & YouTube API Setup Guide

AI YouTube Studio connects to your existing YouTube channel strictly via **official Google OAuth 2.0**. It never requests your Google password, encrypts tokens locally using Fernet (`data/secrets/.keyfile`), and never commits secrets to Git.

## Step 1: Create a Free Google Cloud Project
1. Go to [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project (e.g., `AI-YouTube-Studio-Local`). No billing card is required for YouTube Data/Analytics API free quotas (10,000 units/day).

## Step 2: Enable Official APIs
In **APIs & Services → Library**, enable:
- **YouTube Data API v3**
- **YouTube Analytics API**
- *(Optional)* **YouTube Reporting API**

## Step 3: Configure OAuth Consent Screen
1. Go to **APIs & Services → OAuth consent screen**.
2. Choose **External** (or Internal for Workspace).
3. Fill in App Name (`AI YouTube Studio Local`) and your email.
4. Under **Test Users**, add your own Google account email (while in Testing mode, only you can sign in — no public Google verification needed!).
5. Add minimal scopes:
   - `https://www.googleapis.com/auth/youtube.readonly`
   - `https://www.googleapis.com/auth/yt-analytics.readonly`
   - *(Optional, only if you want direct upload)* `https://www.googleapis.com/auth/youtube.upload`

## Step 4: Create OAuth 2.0 Client ID
1. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**.
2. Select **Web application**.
3. Under **Authorized redirect URIs**, add:
   ```text
   http://127.0.0.1:8765/api/channel/oauth/callback
   ```
4. Download the JSON file (`client_secret_*.json`).

## Step 5: Connect Inside AI YouTube Studio
1. Launch `start.bat` and open **Settings → Official Google OAuth & YouTube Connection**.
2. Click **JSON** to upload your downloaded `client_secret.json` (or paste Client ID & Client Secret).
3. Click **Authorize with Google OAuth** and grant permissions in your browser.
4. Click **Sync My YouTube Channel** to import your real channel profile, videos, analytics, and run your first comprehensive audit.

## Fallback: Importing Impressions & CTR via YouTube Studio CSV
Because YouTube Analytics API v2 does not expose video-level Impressions/CTR for all channels:
1. Open [YouTube Studio](https://studio.youtube.com) → **Analytics** → **Advanced Mode**.
2. Click **Export current view → Comma-separated values (.csv)**.
3. Upload `Table data.csv` via **Settings → Import YouTube Studio CSV**.
