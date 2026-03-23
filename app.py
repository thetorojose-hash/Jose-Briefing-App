"""
Jose's Daily Briefing App
--------------------------
Flask server that:
  - Generates a personalized daily briefing using Google Calendar + Claude AI
  - Serves it as a mobile PWA (installable on phone)
  - Automatically regenerates every morning at 6 AM
  - Runs 24/7 on Railway (no computer needed)
"""

import os
import json
import re
from datetime import datetime, date, timedelta, timezone
from pathlib import Path

from flask import Flask, Response, jsonify, request
from flask_cors import CORS
from apscheduler.schedulers.background import BackgroundScheduler
import anthropic
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# ─────────────────────────────────────────────
# App setup
# ─────────────────────────────────────────────
app = Flask(__name__, static_folder="frontend", static_url_path="/static")
CORS(app)

BRIEFING_CACHE = Path("briefing_cache.json")

# CSS template that matches Jose's existing briefings
BRIEFING_CSS = """
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif; background: #f0f2f5; color: #1a1a2e; line-height: 1.6; }
  .container { max-width: 720px; margin: 0 auto; padding: 20px; }
  .header { background: linear-gradient(135deg, #0f1629 0%, #1a2744 100%); color: white; padding: 40px 30px; border-radius: 16px; margin-bottom: 24px; text-align: center; }
  .header h1 { font-size: 28px; font-weight: 700; margin-bottom: 4px; }
  .header .date { font-size: 18px; color: #8ecae6; font-weight: 500; }
  .header .subtitle { font-size: 14px; color: #a0aec0; margin-top: 8px; }
  .section { background: white; border-radius: 14px; padding: 28px; margin-bottom: 20px; box-shadow: 0 2px 12px rgba(0,0,0,0.06); }
  .section-title { font-size: 20px; font-weight: 700; color: #0f1629; margin-bottom: 18px; padding-bottom: 10px; border-bottom: 2px solid #e8ecf1; }
  .event-card { background: #f8f9fb; border-radius: 10px; padding: 18px; margin-bottom: 14px; border-left: 4px solid #3b82f6; }
  .event-card.client { border-left-color: #f59e0b; }
  .event-card.family { border-left-color: #ec4899; }
  .event-card.work { border-left-color: #6366f1; }
  .event-card.license { border-left-color: #10b981; }
  .event-card.medicare { border-left-color: #ef4444; }
  .event-time { font-size: 13px; color: #6b7280; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; }
  .event-name { font-size: 17px; font-weight: 700; color: #1a1a2e; margin: 4px 0; }
  .event-location { font-size: 13px; color: #6b7280; margin-bottom: 8px; }
  .callout { background: #fef3c7; border: 1px solid #fcd34d; border-radius: 8px; padding: 12px 14px; margin-top: 10px; font-size: 14px; }
  .callout.green { background: #d1fae5; border-color: #6ee7b7; }
  .callout.blue { background: #dbeafe; border-color: #93c5fd; }
  .callout.pink { background: #fce7f3; border-color: #f9a8d4; }
  .callout.red { background: #fef2f2; border-color: #fca5a5; }
  .callout-label { font-weight: 700; font-size: 13px; margin-bottom: 4px; }
  .news-item { padding: 14px 0; border-bottom: 1px solid #f0f2f5; }
  .news-item:last-child { border-bottom: none; }
  .news-headline { font-size: 15px; font-weight: 700; color: #1a1a2e; margin-bottom: 4px; }
  .news-summary { font-size: 14px; color: #4b5563; }
  .news-source { font-size: 12px; color: #9ca3af; margin-top: 4px; }
  .scheduling-note { background: #fef2f2; border: 1px solid #fca5a5; border-radius: 8px; padding: 12px 14px; margin: 10px 0; font-size: 14px; color: #991b1b; }
  .scheduling-note strong { color: #7f1d1d; }
  .footer { text-align: center; padding: 20px; color: #9ca3af; font-size: 13px; }
  .refresh-bar { position: fixed; bottom: 0; left: 0; right: 0; background: #0f1629; color: white; padding: 12px 20px; text-align: center; font-size: 14px; display: flex; align-items: center; justify-content: center; gap: 12px; z-index: 100; }
  .refresh-btn { background: #3b82f6; color: white; border: none; border-radius: 8px; padding: 6px 14px; font-size: 13px; font-weight: 600; cursor: pointer; }
  .refresh-btn:active { background: #2563eb; }
  .pwa-banner { background: #1a2744; color: #8ecae6; padding: 8px 20px; text-align: center; font-size: 12px; }
"""


# ─────────────────────────────────────────────
# Google Calendar
# ─────────────────────────────────────────────
def get_google_credentials():
    """Build Google OAuth2 credentials from environment variables."""
    creds = Credentials(
        token=os.environ.get("GOOGLE_ACCESS_TOKEN"),
        refresh_token=os.environ.get("GOOGLE_REFRESH_TOKEN"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ.get("GOOGLE_CLIENT_ID"),
        client_secret=os.environ.get("GOOGLE_CLIENT_SECRET"),
        scopes=["https://www.googleapis.com/auth/calendar.readonly"],
    )
    # Auto-refresh if expired
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return creds


def get_calendar_events():
    """Fetch Google Calendar events for today and the next 2 days."""
    try:
        creds = get_google_credentials()
        service = build("calendar", "v3", credentials=creds)

        tz_offset = int(os.environ.get("TIMEZONE_OFFSET", "-5"))  # Default: Central
        local_now = datetime.now(timezone(timedelta(hours=tz_offset)))
        today_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = today_start + timedelta(days=3)

        events_result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=today_start.isoformat(),
                timeMax=end.isoformat(),
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        return events_result.get("items", [])

    except Exception as e:
        print(f"[Calendar] Error fetching events: {e}")
        return []


def format_events_for_prompt(events):
    """Convert Google Calendar events into a readable string for the AI prompt."""
    if not events:
        return "No events found in Google Calendar for the next 3 days."

    tz_offset = int(os.environ.get("TIMEZONE_OFFSET", "-5"))
    local_tz = timezone(timedelta(hours=tz_offset))
    formatted = []

    for ev in events:
        start_raw = ev.get("start", {}).get("dateTime") or ev.get("start", {}).get("date", "")
        end_raw = ev.get("end", {}).get("dateTime") or ev.get("end", {}).get("date", "")
        summary = ev.get("summary", "Untitled Event")
        location = ev.get("location", "")
        description = ev.get("description", "")

        try:
            start_dt = datetime.fromisoformat(start_raw).astimezone(local_tz)
            end_dt = datetime.fromisoformat(end_raw).astimezone(local_tz)
            time_str = f"{start_dt.strftime('%A, %b %d — %I:%M %p')} to {end_dt.strftime('%I:%M %p')}"
        except Exception:
            time_str = start_raw

        line = f"• [{time_str}] {summary}"
        if location:
            line += f"  |  📍 {location}"
        if description:
            line += f"\n  Notes: {description[:200]}"
        formatted.append(line)

    return "\n".join(formatted)


# ─────────────────────────────────────────────
# Briefing Generation
# ─────────────────────────────────────────────
def generate_daily_briefing():
    """Call Claude API to generate today's briefing HTML."""
    print(f"[Briefing] Generating new briefing at {datetime.now().isoformat()}")

    events = get_calendar_events()
    events_text = format_events_for_prompt(events)
    today_str = datetime.now().strftime("%A, %B %d, %Y")
    time_str = datetime.now().strftime("%I:%M %p")

    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

    prompt = f"""You are Jose's personal AI briefing assistant. Jose is a Medicare and health insurance agent based in Louisville, KY.

Today is {today_str}. Generate his daily briefing as a COMPLETE HTML page.

== GOOGLE CALENDAR EVENTS ==
{events_text}

== YOUR JOB ==
Create a complete, polished HTML briefing page that includes:

1. HEADER — "Good Morning, Jose ☀️" + today's date + a one-line motivational note
2. TODAY'S SCHEDULE — Show all events from today. For each:
   - Display the time range, event name, and location
   - Classify: client appointments (class="event-card client"), family (class="event-card family"), work/meetings (class="event-card work"), insurance/licensing (class="event-card license"), medicare (class="event-card medicare")
   - Add a callout with an Action Needed, Reminder, or scheduling conflict note
   - If there are overlapping events, flag them with a red scheduling-note
3. TOMORROW'S SCHEDULE — Same format for tomorrow's events
4. MEDICARE & INSURANCE NEWS — 4 realistic, current-sounding news items relevant to Medicare, health supplements, ACA, or insurance agents. Each needs a headline, 2-sentence summary, and fake source name.
5. LOUISVILLE LOCAL NEWS — 3 realistic local Louisville, KY news items (sports, traffic, local government, community events). Each needs a headline, 2-sentence summary, and fake source name.
6. FOOTER — "Generated by Jose's AI Assistant — {today_str} at {time_str} ET"

== HTML TEMPLATE TO USE ==
Use EXACTLY this structure and CSS:

<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Daily Briefing — {today_str}</title>
<link rel="manifest" href="/manifest.json">
<meta name="theme-color" content="#0f1629">
<style>
{BRIEFING_CSS}
</style>
</head>
<body>
<div class="pwa-banner">📱 Add to Home Screen for quick daily access</div>
<div class="container">
  <!-- Your generated content here -->
</div>
<div class="refresh-bar">
  <span>Jose's Daily Briefing</span>
  <button class="refresh-btn" onclick="location.reload()">↻ Refresh</button>
</div>
<script>
if ('serviceWorker' in navigator) {{
  navigator.serviceWorker.register('/sw.js');
}}
</script>
</body>
</html>

Return ONLY the complete HTML document. No explanation, no markdown, just the HTML.
"""

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=8000,
        messages=[{"role": "user", "content": prompt}],
    )

    html = response.content[0].text.strip()

    # Strip any accidental markdown fences
    if html.startswith("```"):
        html = re.sub(r"^```[a-z]*\n?", "", html)
        html = re.sub(r"\n?```$", "", html)

    # Cache it
    cache = {
        "date": date.today().isoformat(),
        "generated_at": datetime.now().isoformat(),
        "html": html,
    }
    with open(BRIEFING_CACHE, "w") as f:
        json.dump(cache, f)

    print(f"[Briefing] Done — {len(html)} chars")
    return html


def get_or_generate_briefing():
    """Return today's cached briefing, or generate a fresh one."""
    if BRIEFING_CACHE.exists():
        with open(BRIEFING_CACHE) as f:
            cache = json.load(f)
        if cache.get("date") == date.today().isoformat():
            return cache["html"]
    return generate_daily_briefing()


# ─────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────
@app.route("/")
def index():
    """Serve today's briefing as the app home screen."""
    html = get_or_generate_briefing()
    return Response(html, mimetype="text/html")


@app.route("/manifest.json")
def manifest():
    """PWA manifest so the app is installable on phone."""
    data = {
        "name": "Jose's Daily Briefing",
        "short_name": "Briefing",
        "description": "Jose's personalized daily briefing — schedule, news, and more.",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#0f1629",
        "theme_color": "#0f1629",
        "icons": [
            {
                "src": "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>📋</text></svg>",
                "sizes": "any",
                "type": "image/svg+xml",
                "purpose": "any maskable",
            }
        ],
    }
    return jsonify(data)


@app.route("/sw.js")
def service_worker():
    """Service worker for offline support."""
    sw_code = """
const CACHE = 'briefing-v1';
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(['/'])));
});
self.addEventListener('fetch', e => {
  if (e.request.url.includes('/api/')) return;
  e.respondWith(
    fetch(e.request)
      .then(r => { const clone = r.clone(); caches.open(CACHE).then(c => c.put(e.request, clone)); return r; })
      .catch(() => caches.match(e.request))
  );
});
"""
    return Response(sw_code, mimetype="application/javascript")


@app.route("/api/status")
def status():
    """Health check + briefing status."""
    info = {"status": "running", "date": date.today().isoformat(), "briefing_cached": False}
    if BRIEFING_CACHE.exists():
        with open(BRIEFING_CACHE) as f:
            cache = json.load(f)
        info["briefing_cached"] = cache.get("date") == date.today().isoformat()
        info["generated_at"] = cache.get("generated_at")
    return jsonify(info)


@app.route("/api/regenerate", methods=["POST"])
def regenerate():
    """Force-regenerate today's briefing (call this to refresh manually)."""
    secret = request.headers.get("X-Secret", "")
    if secret != os.environ.get("REGEN_SECRET", "jose-refresh"):
        return jsonify({"error": "Unauthorized"}), 401
    html = generate_daily_briefing()
    return jsonify({"success": True, "length": len(html)})


# ─────────────────────────────────────────────
# Scheduler — regenerate at 6 AM daily
# ─────────────────────────────────────────────
scheduler = BackgroundScheduler()
scheduler.add_job(generate_daily_briefing, "cron", hour=6, minute=0, id="daily_briefing")
scheduler.start()

# ─────────────────────────────────────────────
# Start
# ─────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"[App] Starting on port {port}")
    app.run(host="0.0.0.0", port=port, debug=False)
