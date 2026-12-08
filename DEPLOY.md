# Put WORLDVIEW on the internet (always on)

Result: a normal `https://…` address that anyone can open in Chrome or Safari, on any phone or computer, and that keeps
collecting news 24/7 even when your Mac is off. Takes about 15 minutes. You need two free accounts.

## FREE version (default `render.yaml`)
Costs nothing. Two limits to know:
1. **It sleeps** when nobody visits for ~15 minutes, and the first visitor then waits up to a minute. To keep it awake, make a free account at https://uptimerobot.com, add an **HTTP(s) monitor** for `https://YOUR-APP.onrender.com/healthz` every 5 minutes. A free Render service has enough monthly hours to run all month.
2. **No permanent disk.** When Render restarts it, the news database is rebuilt from the feeds in about a minute (last 7 days). Only saved items and reading history are lost. If you want them kept, use `render-paid.yaml.example` instead (rename it to `render.yaml`).
Free plans and their limits change, so check render.com/pricing before relying on them.

## What the paid version costs
Always-on hosting is not free (free plans go to sleep, and a sleeping site stops collecting news).
This guide uses **Render**'s "Starter" web service plus a small disk. Check Render's pricing page for the current price
(roughly the cost of a coffee or two per month at the time of writing).
Other hosts (Fly.io, Railway) can run the same `Dockerfile` if you prefer.

## Step 1 — put the code on GitHub
1. Create a free account at https://github.com and make a **new private repository** named `worldview` (leave it empty).
2. In Terminal, run these (replace `YOUR-NAME`):

```bash
cd ~/WORLDVIEW
git remote add origin https://github.com/YOUR-NAME/worldview.git
git branch -M main
git push -u origin main
```
GitHub will ask you to sign in the first time. Your API key and database are NOT uploaded (`.gitignore` excludes them).

## Step 2 — deploy on Render
1. Create a free account at https://render.com and connect your GitHub.
2. **New → Blueprint**, pick the `worldview` repository. Render reads `render.yaml` and sets everything up.
3. When asked for `ANTHROPIC_API_KEY`, paste your key to turn on the AI features (or leave it blank for now).
4. Click **Apply**. After a few minutes you get an address like `https://worldview-xxxx.onrender.com`. That is your link.

The site fills itself with news within a minute of the first start and then refreshes every 5 minutes.

## Free AI (no Anthropic key)
On your Mac: double-click `SET-FREE-AI.command` and pick Groq, Gemini or OpenRouter (each has a free key; check their pages for current limits).
On Render: add `WORLDVIEW_LLM_PROVIDER` (e.g. `groq`) and `WORLDVIEW_LLM_API_KEY`. If an Anthropic key is also set, Claude is used.
Free tiers have rate limits and their own data terms, so do not type personal information into the AI.

## Safety built in for a public site
- Maintenance endpoints (`/api/refresh`) only work from the server itself or with the `WORLDVIEW_ADMIN_TOKEN` that Render generates.
- AI requests are rate-limited per visitor (25 per 10 minutes) so nobody can run up your AI bill.
- Visitors are anonymous: there are no accounts, and each browser keeps its own saved items and preferences.
- Basic security headers are on.

## Things you might want to change before sharing widely
- **WORLDVIEW Junior** no longer has a parent PIN. Anyone with the link can use its parent area. If children will use the
  public site, ask me to add the PIN back, or to hide the parent area on the public version.
- To add your own domain name (e.g. `worldview.com`), use Render's *Custom Domains* setting after deploying.
