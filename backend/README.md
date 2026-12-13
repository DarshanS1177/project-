# WeatherGPT backend

FastAPI service for current weather, forecasts, coastal alerts, reference bulletins, and a free grounded weather chat responder.

## Run locally

From this folder in PowerShell:

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

SQLite is the default database and is created automatically. No paid AI or translation keys are required.

Health check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)  
API docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

## Chat and languages

`POST /api/v1/chat` retrieves current weather and related reference bulletins, then builds a short answer for the question type. The local responder needs no AI account.

Translations use curated offline phrases first, then Sarvam Mayura / Sarvam Translate when `SARVAM_API_KEY` is configured, with MyMemory as a free fallback. Sarvam provides context-aware Indian-language translation; its use may incur charges. Hindi and Kannada also have local phrase fallbacks. Natural speech for supported Indian languages uses Sarvam Bulbul when the same key is configured; otherwise the browser voice is used.

## Main endpoints

- `GET /api/v1/weather`
- `GET /api/v1/weather/map-grid`
- `GET /api/v1/farming/advisory`
- `GET /api/v1/alerts/local`
- `GET /api/v1/alerts/coastal`
- `POST /api/v1/chat`
- `POST /api/v1/rag/ingest`
- `POST /api/v1/evaluate`

Live weather and translation need internet access. When data is stale or unavailable, the response includes its source and freshness information.

