# Instagram grid setup

The homepage has six square spaces directly below the orange Affiliated Faculty section: three columns on desktop and two on phones. Posts open on Instagram in a new tab. Images, reels (using their cover thumbnails) and carousel covers are supported. The six newest posts are shown by publication time, independently of pinned posts. If the account has fewer posts, the remaining spaces link to the profile.

## Connect @penn_mediated once

1. Use a Business or Creator account for @penn_mediated. In the [Meta App Dashboard](https://developers.facebook.com/apps/), create/configure an app with **Instagram API with Instagram Login**, add the account and grant **instagram_business_basic**. For an account you manage and have added to the app, Standard Access is sufficient. Follow [Meta's setup guide](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/get-started/).
2. Generate a **long-lived Instagram User access token** for that account. Use the Instagram Login token, not a Facebook Page token. See [Meta's token instructions](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/business-login/).
3. In this repository, open **Settings → Secrets and variables → Actions → New repository secret**. Add **INSTAGRAM_ACCESS_TOKEN** with that value. Never paste credentials into HTML, JSON, a commit or an issue.
4. For unattended token renewal, add **INSTAGRAM_SECRET_WRITER_TOKEN**: a fine-grained GitHub personal access token limited to **PennMEDIATED/home**, with repository **Secrets: Read and write**. Organization approval may be required. The built-in GITHUB_TOKEN cannot update repository secrets. The weekly job refreshes the Instagram token and securely replaces the secret; the returned token is masked and never committed. The initial Instagram token must be at least 24 hours old before a refresh. If you omit this optional secret, replace INSTAGRAM_ACCESS_TOKEN manually before its 60-day expiry. If the GitHub token expires or Instagram access is revoked, reconnect/update the relevant secret.
5. After merging this branch, open **Actions → Refresh Instagram grid → Run workflow** to populate it immediately. Scheduled workflows run on the default branch, hourly at minute 17 (GitHub may delay scheduled jobs). An additional Monday run renews the token when the writer secret exists. No post-by-post changes are needed.

Until an authorized API token is configured and the first sync succeeds, the grid contains six neutral profile-link spaces, not fabricated posts. This branch does not change the production homepage until merged. GitHub's existing branch preview workflow publishes a visual preview on branch push; automatic refresh/publishing is fully connected after the workflows are on the default branch.

## How updates work

- `scripts/sync_instagram.py` validates that the token belongs to @penn_mediated, reads the media edge, downloads and optimizes six covers as WebP (up to 960px, quality 88), records their real dimensions and writes `assets/instagram/feed.json`. Requests have timeouts and images have size/type checks. No credentials or signed Instagram CDN URLs enter the public feed.
- The workflow commits changes to `assets/instagram/`. The Pages workflow listens for the successful refresh workflow to publish those commits, because bot commits using GITHUB_TOKEN do not trigger a second push workflow.
- Local image copies keep the grid visible if signed CDN URLs expire. Failed API/image downloads leave the published feed intact. A successful refresh removes deleted/old posts and their cached images. Disable the workflow and remove cached files if disconnecting the account entirely.
- `assets/instagram.js` reads the public JSON and fills at most six spaces. Captions are accessible link labels and are never interpreted as HTML. A feed-load failure leaves the six profile links usable. No third-party feed service, tracking script, autoplay or browser access token is required.
- The existing iframe height observer includes the new section automatically.

## Verify locally

Run from the repository root:

```sh
python3 -m pip install -r requirements-instagram.txt
python3 -m unittest discover -s tests -p 'test_*.py'
node --check assets/instagram.js
python3 -m http.server 8000
```

Open http://localhost:8000 and check desktop and phone widths. The checked-in empty feed is intentional; only the authorized sync job should populate it with real posts. For a one-off local sync, supply INSTAGRAM_ACCESS_TOKEN through your shell's secure environment configuration and run `python3 scripts/sync_instagram.py`. Never commit that environment configuration. Check Actions for refresh failures; the previous cached posts may still be visible even when the connection needs attention.
