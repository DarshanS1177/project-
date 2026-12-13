"""WeatherGPT FastAPI Application Entrypoint (Tiers 1-4)."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from app.api.routes import router
from app.core.config import get_settings
from app.db.seed import seed_database
from app.db.session import get_session_factory, init_engine


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database connection and ensure coastal/bulletin seed data exists."""
    init_engine()
    factory = get_session_factory()
    with factory() as db:
        seed_database(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="WeatherGPT API",
        description=(
            "Source-grounded, role-aware, voice-first multilingual weather intelligence backend "
            "for India with multi-source cross-checking, reference bulletins, browser speech, and free keyless translation, "
            "and complete Indian coastal proximity alerts."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def tier1_dashboard() -> str:
        return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>WeatherGPT — Multilingual Role-Aware Weather Intelligence</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #0f172a; color: #e2e8f0; }
    header { background: #1e293b; padding: 16px 24px; border-bottom: 1px solid #334155; display: flex; justify-content: space-between; align-items: center; }
    main { max-width: 1100px; margin: 24px auto; padding: 0 16px; display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; }
    .card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; }
    input, select, button { padding: 8px 10px; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: #f8fafc; }
    button { background: #0284c7; border-color: #0284c7; cursor: pointer; font-weight: 600; }
    pre { white-space: pre-wrap; font-size: 12px; background: #0f172a; padding: 10px; border-radius: 6px; max-height: 280px; overflow: auto; }
  </style>
</head>
<body>
  <header>
    <div><strong>WeatherGPT</strong> · Source-Grounded · EN / HI / KN · Coastal India</div>
    <a href="/docs" style="color:#38bdf8;">OpenAPI Docs</a>
  </header>
  <main>
    <section class="card">
      <h3>Live Weather, AQI & Role Cards</h3>
      <input id="loc" value="Bengaluru" placeholder="City or coastal point" />
      <select id="role"><option>farmer</option><option>commuter</option><option>fisherman</option><option>student</option><option>general</option></select>
      <button onclick="loadWeather()">Fetch</button>
      <pre id="wxOut">Click Fetch to load live weather & 10-day forecast...</pre>
    </section>
    <section class="card">
      <h3>Coastal Proximity & Alerts</h3>
      <input id="cLoc" value="Kochi" placeholder="Any city/lat,lon" />
      <button onclick="loadCoastal()">Check Coast</button>
      <pre id="coastalOut">Check nearest coastal point across all 13 states/UTs...</pre>
    </section>
    <section class="card" style="grid-column: 1 / -1;">
      <h3>Weather Chat (text and browser voice)</h3>
      <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:8px;">
        <input id="chatQ" style="flex:1; min-width:240px;" value="Can I spray pesticides in Bengaluru today?" />
        <select id="chatLang"><option value="">Auto</option><option value="en">EN</option><option value="hi">HI</option><option value="kn">KN</option></select>
        <button onclick="sendChat()">Ask Chat</button>
        <button onclick="sendVoice()">Ask by voice</button>
      </div>
      <pre id="chatOut">Ask any weather question...</pre>
    </section>
  </main>
  <script>
    async function loadWeather() {
      const loc = encodeURIComponent(document.getElementById('loc').value);
      const role = document.getElementById('role').value;
      const r = await fetch(`/api/v1/weather?location=${loc}&role=${role}`);
      document.getElementById('wxOut').textContent = JSON.stringify(await r.json(), null, 2);
    }
    async function loadCoastal() {
      const loc = encodeURIComponent(document.getElementById('cLoc').value);
      const r = await fetch(`/api/v1/alerts/coastal?location=${loc}`);
      document.getElementById('coastalOut').textContent = JSON.stringify(await r.json(), null, 2);
    }
    async function sendChat() {
      const query = document.getElementById('chatQ').value;
      const language = document.getElementById('chatLang').value || null;
      const r = await fetch('/api/v1/chat', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({query, language})
      });
      document.getElementById('chatOut').textContent = JSON.stringify(await r.json(), null, 2);
    }
    function sendVoice() {
      const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!Recognition) {
        document.getElementById('chatOut').textContent = 'Voice input is not supported here. Type your weather question instead.';
        return;
      }
      const recognition = new Recognition();
      recognition.lang = document.getElementById('chatLang').value || 'en-IN';
      recognition.onresult = event => {
        document.getElementById('chatQ').value = event.results[0][0].transcript;
        sendChat();
      };
      recognition.start();
    }
  </script>
</body>
</html>"""

    return app


app = create_app()
