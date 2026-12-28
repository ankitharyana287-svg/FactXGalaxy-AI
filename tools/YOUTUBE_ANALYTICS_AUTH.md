# One-time YouTube Analytics authorization

The Growth Manager now attempts to read 28-day video analytics (impressions CTR, average percentage viewed and average view duration) and the latest 20 channel comments. It still keeps all replies as drafts.

## Required OAuth scopes

Authorize the same Google account that owns the Fact.xGalaxy YouTube channel with both scopes:

- `https://www.googleapis.com/auth/youtube.readonly`
- `https://www.googleapis.com/auth/yt-analytics.readonly`

The old refresh token cannot gain new scopes by itself. Generate a replacement refresh token with both scopes. Do not paste client secrets or refresh tokens into chat, source code, or a commit.

## Generate a replacement refresh token

1. Open [Google OAuth 2.0 Playground](https://developers.google.com/oauthplayground/).
2. Open the settings gear. Enable **Use your own OAuth credentials** and enter the existing OAuth Client ID and Client Secret locally in the Playground. Do not share them.
3. If the OAuth client is a Web application, add `https://developers.google.com/oauthplayground` to its Authorized redirect URIs in Google Cloud Console, then save.
4. In Step 1, use the custom scope field and enter the two scopes above (one per line, if the interface allows; otherwise space-separated). Authorize the APIs using the Google account that owns the channel.
5. In Step 2, exchange the authorization code for tokens. Copy the **Refresh token** only.
6. In the GitHub repository, open **Settings → Secrets and variables → Actions**. Edit the existing `YOUTUBE_REFRESH_TOKEN` secret and replace its value with the new refresh token. Keep the existing client ID and client secret unchanged.
7. Run **Actions → Fact.xGalaxy Daily Content Factory → Run workflow**. Open the generated `growth-reports/latest-report.md` artifact/commit and check whether analytics and comments are available.

If Google does not return a refresh token, revoke the old Playground grant for this app or repeat consent with offline access enabled in Playground settings. Never publish the token.

## What the report will contain

- Latest 20 uploads: public views, likes and comment counts.
- Last 28 days: video views, impressions CTR, average percentage viewed and average view duration (when YouTube Analytics returns them).
- Up to 20 latest channel comments, with a friendly Hinglish reply draft.
- Three title-refresh ideas for low-view uploads.

YouTube may omit CTR for videos with too few eligible impressions. Shorts analytics and metrics can vary by reporting availability. The script reports permission/API errors instead of inventing values. It never posts comments or changes titles.
