# Jose's Daily Briefing App — Deployment Guide

This app lives in the cloud on Railway and generates your personalized daily briefing
every morning at 6 AM automatically — no computer needed.

---

## What You'll Need

- A free **Railway** account → railway.app
- A free **Google Cloud** account (for Calendar access) → console.cloud.google.com
- Your **Anthropic API key** → console.anthropic.com
- **GitHub** account (free) to host the code → github.com

---

## Step 1 — Get Your Anthropic API Key

1. Go to console.anthropic.com → Log in
2. Click **API Keys** in the left sidebar
3. Click **Create Key** → name it "Jose Briefing App"
4. Copy the key — looks like `sk-ant-...`
5. Save it somewhere safe (you'll need it in Step 4)

---

## Step 2 — Set Up Google Calendar Access

1. Go to console.cloud.google.com → Create a new project (name it "Jose Briefing")
2. In the sidebar, go to **APIs & Services → Library**
3. Search for "Google Calendar API" → Click it → Click **Enable**
4. Go to **APIs & Services → Credentials**
5. Click **Create Credentials → OAuth Client ID**
6. Application type: **Desktop app** → Name it "Briefing App" → Click Create
7. Download the JSON — you'll see a `client_id` and `client_secret` inside
8. On your computer, open Terminal and run:
   ```
   pip install google-auth-oauthlib
   ```
9. Open `get_google_token.py` in this folder
10. Paste your `client_id` and `client_secret` at the top of the file
11. Run it: `python get_google_token.py`
12. A browser window opens — log in with your Google account → Click Allow
13. The terminal will print your 4 tokens — copy them all

---

## Step 3 — Push Code to GitHub

1. Go to github.com → Click **New Repository**
2. Name it `jose-briefing-app` → Set to **Private** → Click Create
3. On your computer, open Terminal in the `jose-briefing-app` folder and run:
   ```
   git init
   git add .
   git commit -m "Initial briefing app"
   git remote add origin https://github.com/YOUR_USERNAME/jose-briefing-app.git
   git push -u origin main
   ```

---

## Step 4 — Deploy to Railway

1. Go to railway.app → Sign up / Log in with GitHub
2. Click **New Project → Deploy from GitHub repo**
3. Select your `jose-briefing-app` repo
4. Railway will detect it's a Python app and start building
5. Once deployed, click your project → Go to **Variables** tab
6. Add these environment variables (click "Add Variable" for each):

   | Variable Name          | Value                              |
   |------------------------|------------------------------------|
   | `ANTHROPIC_API_KEY`    | Your Anthropic key (sk-ant-...)    |
   | `GOOGLE_CLIENT_ID`     | From Step 2                        |
   | `GOOGLE_CLIENT_SECRET` | From Step 2                        |
   | `GOOGLE_ACCESS_TOKEN`  | From Step 2                        |
   | `GOOGLE_REFRESH_TOKEN` | From Step 2                        |
   | `TIMEZONE_OFFSET`      | `-5` (Louisville = Central Time)   |
   | `REGEN_SECRET`         | Pick any password (e.g. `jose2026`)|

7. Railway will redeploy automatically
8. Click **Settings** → find your app URL (looks like `jose-briefing.up.railway.app`)

---

## Step 5 — Install the App on Your Phone

1. On your iPhone, open **Safari**
2. Go to your Railway app URL (e.g. `https://jose-briefing.up.railway.app`)
3. Tap the **Share** button (box with arrow pointing up)
4. Scroll down and tap **Add to Home Screen**
5. Tap **Add** — it now appears on your home screen like a real app!

**On Android:** Open Chrome → tap the 3-dot menu → "Add to Home screen"

---

## How It Works Day-to-Day

- Every morning at **6:00 AM**, the app automatically generates your new briefing
- It pulls your Google Calendar events and uses Claude AI to build the full briefing
- When you open the app on your phone, you see today's briefing instantly
- Hit the **↻ Refresh** button at the bottom anytime to force a manual refresh
- Even with no internet, you'll see the last briefing (offline mode)

---

## Free Tier Limits

- **Railway**: $5/month credit — your app should stay within free tier easily
- **Anthropic API**: You're charged per briefing (~$0.03-0.08 per day with Claude Opus)
- **Google Calendar API**: Completely free

Monthly cost estimate: ~$2–5 total

---

## Adding More Agents Later

Once this is running, we can add new endpoints to the same app:
- `/medicare-research` — Medicare plan & supplement research agent
- `/email-draft` — Email drafting agent
- `/data-digest` — Weekly spreadsheet summary agent

These will all live at the same Railway URL, like tabs in your app.
