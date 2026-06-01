import os
import httpx
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

app = FastAPI(title="TD Tracker")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

# ── Time / window config ──────────────────────────────────────────
# Mountain Daylight Time = UTC-6 (NFL season runs MDT → MST, adjust if needed)
MT = timezone(timedelta(hours=-6))

AFTERNOON_START_MT  = 14   # 2:00 PM MT  →  4:00 PM ET
SUNDAY_NIGHT_START  = 18   # 6:00 PM MT  →  8:15 PM ET (SNF)

ESPN_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
ESPN_SUMMARY    = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary"


def get_window(kickoff_mt_hour: int) -> str:
    if kickoff_mt_hour < AFTERNOON_START_MT:
        return "morning"
    elif kickoff_mt_hour < SUNDAY_NIGHT_START:
        return "afternoon"
    else:
        return "sunday_night"


def parse_scorer(play_text: str) -> str:
    """Extract the scoring player from ESPN play description text."""
    if play_text.startswith("("):
        idx = play_text.find(")")
        if idx != -1:
            play_text = play_text[idx + 2:].strip()
    for keyword in [" rush", " pass", " run ", " return", " reception", " fumble", " punt", " kick"]:
        ki = play_text.lower().find(keyword)
        if ki > 0:
            return play_text[:ki].strip()
    parts = play_text.split()
    return " ".join(parts[:2]) if len(parts) >= 2 else play_text


# ── Health ────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok"}


# ── TD API ───────────────────────────────────────────────────────
@app.get("/api/touchdowns")
async def get_touchdowns():
    now_mt = datetime.now(MT)

    if now_mt.weekday() != 6:
        return {
            "is_sunday": False,
            "date": now_mt.strftime("%Y-%m-%d"),
            "touchdowns": [],
            "game_windows": {}
        }

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(ESPN_SCOREBOARD, params={"limit": 20})
        resp.raise_for_status()
        board = resp.json()

    games = board.get("events", [])
    touchdowns = []
    game_windows = {}

    async with httpx.AsyncClient(timeout=10) as client:
        for game in games:
            game_id = game.get("id")
            if not game_id:
                continue

            date_str = game.get("date", "")
            try:
                utc_time = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                mt_time = utc_time.astimezone(MT)
                window = get_window(mt_time.hour)
            except Exception:
                window = "morning"

            comps = game.get("competitions", [{}])[0]
            teams = {}
            for comp in comps.get("competitors", []):
                teams[comp.get("homeAway")] = comp.get("team", {}).get("abbreviation", "?")

            home_team = teams.get("home", "?")
            away_team = teams.get("away", "?")

            game_windows[game_id] = {
                "window": window,
                "home": home_team,
                "away": away_team,
                "status": game.get("status", {}).get("type", {}).get("description", ""),
            }

            try:
                sum_resp = await client.get(ESPN_SUMMARY, params={"event": game_id})
                sum_resp.raise_for_status()
                summary = sum_resp.json()
            except Exception:
                continue

            for play in summary.get("scoringPlays", []):
                if "touchdown" not in play.get("type", {}).get("text", "").lower():
                    continue

                play_id  = str(play.get("id", ""))
                team_abbr = play.get("team", {}).get("abbreviation", "?")
                play_text = play.get("text", "")
                scorer    = parse_scorer(play_text)
                period    = play.get("period", {}).get("number", 0)
                clock     = play.get("clock", {}).get("displayValue", "")

                touchdowns.append({
                    "id":        f"{game_id}_{play_id}",
                    "game_id":   game_id,
                    "window":    window,
                    "team":      team_abbr,
                    "scorer":    scorer,
                    "play_text": play_text,
                    "period":    period,
                    "clock":     clock,
                    "home":      home_team,
                    "away":      away_team,
                })

    return {
        "is_sunday":   True,
        "date":        now_mt.strftime("%Y-%m-%d"),
        "touchdowns":  touchdowns,
        "game_windows": game_windows,
        "fetched_at":  datetime.now(timezone.utc).isoformat(),
    }


# ── Serve static PWA (must come AFTER API routes) ─────────────────
# Files live at the repo root alongside main.py
app.mount("/icons", StaticFiles(directory="icons"), name="icons")

@app.get("/sw.js")
def service_worker():
    return FileResponse("sw.js", media_type="application/javascript")

@app.get("/manifest.json")
def manifest():
    return FileResponse("manifest.json", media_type="application/json")

@app.get("/{full_path:path}")
def serve_app(full_path: str):
    return FileResponse("index.html")
