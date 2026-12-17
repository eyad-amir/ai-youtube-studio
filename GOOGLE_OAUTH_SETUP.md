# Connect a channel

1. In [Google Cloud Console](https://console.cloud.google.com/) enable YouTube Data API v3 and YouTube Analytics API. Configure the consent screen and add the owner as a test user where applicable.
2. Create a Web application client with the exact redirect URI `http://127.0.0.1:8765/api/channel/oauth/callback`. Keep the JSON private.
3. In Settings import the JSON and leave upload unchecked. Authorize on Google in the same app session. Return to Settings, select an upload history limit and sync. Verify the account and last import. A stored token alone cannot prove continuing access.
4. Read-only scopes are youtube.readonly and yt-analytics.readonly. Request youtube.upload separately only when ready. Disconnect removes the local token and preserves history. Revoke Google-side access separately when needed.

[OAuth flow](https://developers.google.com/identity/protocols/oauth2/web-server) uses a one-time state. Restart authorization after a backend restart or ten minutes. Check [Analytics channel reports](https://developers.google.com/youtube/analytics/channel_reports) for metric availability. The current query covers roughly one year. The [videos.insert restrictions](https://developers.google.com/youtube/v3/docs/videos/insert) can force private visibility for unverified API projects created after 28 July 2020 until a compliance audit. Consent verification and project audits are separate. No live account or upload was tested.
