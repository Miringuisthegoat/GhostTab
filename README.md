# 👻 GhostTab — Browser Behavior Intelligence

> *AI-powered cyberpunk browser analytics. Track. Analyze. Optimize.*

---

## What is GhostTab?

GhostTab is a Chrome extension + FastAPI backend that transforms your browser into an intelligent self-monitoring system. It tracks tab activity in real time, categorizes websites, scores your focus and productivity, and generates behavioral insights — all visualized in a neo-brutalist cyberpunk dashboard.

---

## Architecture

```
┌────────────────────────────────────────────────────────────┐
│  CHROME EXTENSION (Manifest V3)                            │
│                                                            │
│  background.js (Service Worker)                            │
│  ├─ Tab event listeners (activated, updated, removed)      │
│  ├─ Session tracker (start/commit sessions)                │
│  ├─ Category engine (domain → category mapping)            │
│  ├─ Scoring engine (focus / productivity / burnout)        │
│  ├─ Alarm-driven sync → FastAPI every 30s                  │
│  └─ Message handler (popup ↔ worker IPC)                   │
│                                                            │
│  popup.html + popup.js + styles.css + charts.js            │
│  └─ Cyberpunk dashboard with live Chart.js visualizations  │
└─────────────────────────────┬──────────────────────────────┘
                              │ HTTP POST /api/sync
                              │ (every 30 seconds)
                              ▼
┌────────────────────────────────────────────────────────────┐
│  FASTAPI BACKEND (Python)                                   │
│                                                            │
│  app.py              — Server entrypoint + CORS config     │
│  database.py         — SQLite layer (WAL mode)             │
│  analytics.py        — Aggregation + trend engine          │
│  categorizer.py      — Server-side domain classifier       │
│                                                            │
│  routes/                                                   │
│  ├─ sync.py          POST /api/sync                        │
│  ├─ analytics.py     GET  /api/analytics/summary           │
│  └─ insights.py      GET  /api/insights                    │
│                                                            │
│  models/__init__.py  — Pydantic schemas                    │
│  utils/__init__.py   — Shared helpers                      │
└─────────────────────────────┬──────────────────────────────┘
                              │
                              ▼
                    SQLite (ghosttab.db)
                    ├─ browsing_sessions
                    ├─ domain_stats
                    └─ session_scores
```

---

## Project Structure

```
ghosttab/
│
├── extension/
│   ├── manifest.json        Chrome Extension Manifest V3
│   ├── background.js        Service worker — tracking engine
│   ├── popup.html           Dashboard UI
│   ├── popup.js             Dashboard controller
│   ├── styles.css           Cyberpunk CSS
│   ├── charts.js            Chart.js rendering module
│   └── icons/               Extension icons (16/32/48/128px)
│
├── backend/
│   ├── app.py               FastAPI application
│   ├── database.py          SQLite layer
│   ├── analytics.py         Analytics aggregation engine
│   ├── categorizer.py       Domain category classifier
│   ├── models/
│   │   └── __init__.py      Pydantic request/response models
│   ├── routes/
│   │   ├── sync.py          POST /api/sync
│   │   ├── analytics.py     GET /api/analytics/*
│   │   └── insights.py      GET /api/insights
│   ├── utils/
│   │   └── __init__.py      Utility functions
│   └── requirements.txt
│
└── README.md
```

---

## Installation

### Prerequisites

- Google Chrome 120+
- Python 3.11+
- Node.js (optional, for future frontend tooling)

---

### 1. Backend Setup

```bash
# Navigate to backend
cd ghosttab/backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate        # macOS/Linux
# venv\Scripts\activate         # Windows

# Install dependencies
pip install -r requirements.txt

# Start the API server
python app.py
```

The backend will start at `http://127.0.0.1:8000`.

**API Docs:** Open `http://127.0.0.1:8000/docs` for interactive Swagger UI.

---

### 2. Extension Setup

1. Open Chrome and navigate to `chrome://extensions/`
2. Enable **Developer Mode** (toggle in top-right)
3. Click **"Load unpacked"**
4. Select the `ghosttab/extension/` folder
5. Pin GhostTab to your toolbar
6. Click the 👻 icon to open the dashboard

---

### 3. VS Code Setup

```bash
# Recommended extensions:
# - Python (ms-python.python)
# - Pylance
# - ESLint
# - Prettier

# Open workspace
code ghosttab/

# Install Python tools
pip install black isort pylint

# Format backend
cd backend && black . && isort .
```

**Recommended `.vscode/settings.json`:**
```json
{
  "python.defaultInterpreterPath": "${workspaceFolder}/backend/venv/bin/python",
  "editor.formatOnSave": true,
  "python.formatting.provider": "black",
  "[javascript]": { "editor.defaultFormatter": "esbenp.prettier-vscode" }
}
```

---

## API Reference

### `POST /api/sync`
Receives browsing telemetry from the extension.
```json
{
  "timestamp": 1700000000000,
  "sessionStart": 1699990000000,
  "scores": {
    "focusScore": 72,
    "productivityScore": 68,
    "distractionScore": 25,
    "burnoutProbability": 18,
    "tabSwitchCount": 12,
    "sessionDurationMin": 45
  },
  "topDomains": [...],
  "activityLog": [...]
}
```

### `GET /api/analytics/summary?days=7`
Returns 7-day analytics summary with category breakdown and score trends.

### `GET /api/analytics/scores?hours=24`
Returns raw score history for chart rendering.

### `GET /api/insights?days=7&limit=3`
Returns top behavioral insights from rule-based analysis engine.

---

## Scoring System

| Score | Formula | What It Means |
|---|---|---|
| **Focus Score** | `100 - (switch_rate × 3) - (distraction × 0.3)` | Cognitive continuity |
| **Productivity Score** | `(productive_time / total_time) × 100 - switch_penalty` | Value-generating activity ratio |
| **Distraction Score** | `(distracting_time / total_time) × 100 + switch_penalty` | Attention leakage |
| **Burnout Probability** | `(session_hours × 15) + (late_night × 25) + (switch_rate × 5)` | Cognitive fatigue accumulation |

---

## Website Categories

| Category | Examples | Color |
|---|---|---|
| Productive | GitHub, Notion, Figma, AWS | 🟢 `#00ff88` |
| Educational | Wikipedia, Coursera, MDN | 🔵 `#00d4ff` |
| Social Media | Twitter, Reddit, Instagram | 🟠 `#ff6b35` |
| Entertainment | YouTube, Netflix, Twitch | 🔴 `#ff3366` |
| Distracting | 9gag, BuzzFeed, Imgur | 🟡 `#ffcc00` |
| News | BBC, HN, TechCrunch | 🟣 `#aa88ff` |

---

## Future Roadmap

### Phase 2 — ML Intelligence
- [ ] scikit-learn anomaly detection for unusual browsing patterns
- [ ] Time-series forecasting for focus prediction
- [ ] Personalized category learning (user corrections train the model)
- [ ] NLP-based URL/title analysis for uncategorized sites

### Phase 3 — Platform Features
- [ ] Web dashboard (React + Recharts) at localhost:3000
- [ ] Weekly behavioral reports (PDF export)
- [ ] Cross-device sync via authenticated API
- [ ] Chrome Web Store publication
- [ ] Team analytics (aggregate, anonymized)
- [ ] Focus mode integration (auto-block distractions when focus < threshold)

### Phase 4 — Startup Scale
- [ ] PostgreSQL migration (replace SQLite)
- [ ] Redis caching for analytics queries
- [ ] Celery background workers for heavy analytics
- [ ] Docker Compose deployment
- [ ] User authentication (OAuth2 + JWT)
- [ ] SaaS billing integration

---

## Privacy

- All data is stored **locally** on your machine (SQLite)
- The extension only communicates with `localhost:8000`
- No data leaves your device
- Activity log is purged on session reset

---

## License

MIT — build whatever you want with this.

---

*GhostTab — Know your mind. Master your browser.*
