# WORLDVIEW, completely free and independent (GitHub Pages)

No server, no card, no monthly bill, and it keeps updating with your Mac off. GitHub fetches the news every ~5 minutes
and republishes the site. (Terms can change; check github.com/pricing if in doubt.)

## One-time setup (about 10 minutes)
1. Make a free account at https://github.com (skip if you have one).
2. Create a new repo at https://github.com/new
   - **Name:** any name, e.g. `WORLDVIEW` (your site will be `YOUR-NAME.github.io/WORLDVIEW/`). Naming it `YOUR-NAME.github.io` instead gives the shorter address `YOUR-NAME.github.io`.
   - **Visibility: Public** (GitHub's free automatic runs are for public repos; your keys are never in this code)
   - leave every checkbox empty
3. Double-click **PUBLISH-TO-GITHUB.command** on your Desktop, paste the repo address, and sign in with a Personal Access Token
   (GitHub > Settings > Developer settings > Personal access tokens > classic, tick `repo` and `workflow`).
4. In the repo: **Settings > Pages > Build and deployment > Source: GitHub Actions**.
5. **Actions** tab > **Update news** > **Run workflow**. After 3-4 minutes your site is live at `https://YOUR-NAME.github.io/REPO-NAME/` (or `https://YOUR-NAME.github.io` for a repo named that way).

From then on it refreshes itself about every 5 minutes (GitHub may start runs a few minutes late).

## Good to know
- If nobody touches the repo for 60 days, GitHub pauses scheduled runs. Open the Actions tab and press **Enable** to resume.
- Saved items, follows, chats and Junior profiles are kept in each visitor's own browser (no accounts, nothing on a server).
- The AI shows built-in cited quick answers. No AI service is used, so nothing can cost money.
- Stories are built from the last few days of publishers' summaries; full stories link to the publishers.

## Optional: breaking ticker every minute (free Cloudflare Worker)
1. Free account at https://dash.cloudflare.com (no card for Workers free).
2. Workers & Pages > Create > Worker > paste the contents of `worker/feed-proxy.js` > Deploy. Copy its address (`https://something.workers.dev`).
3. Put it in `static/config.json` as `{"proxy": "https://something.workers.dev"}`, commit and push.
Each visitor's browser then checks fast feeds through it every minute while the page is open and refreshes the ticker.
Free-plan request limits apply; if they are ever exceeded the site simply keeps using the 5-minute edition.
