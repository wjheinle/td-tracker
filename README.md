# Mike & Billy's TD Tracker

Live NFL Sunday touchdown tracker for DraftKings bets.
Deployed on Railway — same setup as Overfly.

---

## Deploy (exactly like Overfly)

### 1. Create GitHub repo

Create a new repo called `td-tracker` on GitHub.
Push the entire contents of this folder to the root:

```bash
git init
git add .
git commit -m "initial"
git remote add origin https://github.com/YOUR_USERNAME/td-tracker.git
git push -u origin main
```

### 2. Deploy on Railway

1. railway.app → New Project → Deploy from GitHub repo
2. Select `td-tracker`
3. Railway auto-detects Python — click Deploy
4. Done in ~60 seconds

### 3. Get your URL + add to iPhone

1. Railway → your service → Settings → Networking → Generate Domain
2. You'll get something like: `https://td-tracker-production.up.railway.app`
3. Open that URL in Safari on your iPhone
4. Tap the Share button → "Add to Home Screen" → "Add"
5. It installs like a native app — same as Overfly

---

## Project structure

```
td-tracker/
├── main.py              # FastAPI — API + serves the PWA
├── requirements.txt
├── railway.toml
├── Procfile
└── static/
    ├── index.html       # The full PWA app
    ├── manifest.json    # iOS install metadata
    ├── sw.js            # Service worker (offline support)
    └── icons/           # App icons (all iOS sizes)
```

## How it works

- FastAPI serves both the `/api/touchdowns` endpoint AND the HTML app
- No separate hosting — one Railway service does everything
- Polls ESPN's public NFL scoreboard every 30 seconds (no API key needed)
- Assigns TDs to Morning / Afternoon / Sunday Night by kickoff time (MT)
- Speaks each TD aloud via the device's text-to-speech
- Works Sunday only (`is_sunday: false` returned on other days)
- Railway free tier = 500 hrs/month — more than enough for Sundays
