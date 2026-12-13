# WeatherGPT — Mini Project (Mobile-ready)

This package contains a React/Vite frontend and a FastAPI backend. It is designed to be opened in a phone browser while both services run on a computer on the **same Wi-Fi network**.

## Run it and open it on your phone

You need a Windows/macOS/Linux computer to host the backend and frontend, plus Python 3.10+ and Node.js 20+ installed. The phone does not need to install Python or Node.

### 1. Start the backend on the computer

Open a terminal in this project folder:

```bash
cd backend
```

Create the environment file (Windows PowerShell: `Copy-Item .env.example .env`; macOS/Linux: `cp .env.example .env`). Then create/install the Python environment:

```bash
python -m venv .venv
```

Windows PowerShell:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

macOS/Linux:
```bash
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Keep this terminal open. The default database is local SQLite; no PostgreSQL or paid AI key is required for basic operation.

### 2. Start the frontend on the computer

Open a **second** terminal in the project folder:

```bash
cd frontend
```

Create the environment file (Windows PowerShell: `Copy-Item .env.example .env`; macOS/Linux: `cp .env.example .env`), then run:

```bash
npm install
npm run dev -- --host 0.0.0.0
```

Keep this terminal open too.

### 3. Open it on your phone

1. Connect the phone and computer to the same Wi-Fi network.
2. Find the computer's local IPv4 address (Windows: run `ipconfig` and use the IPv4 address under Wi-Fi; macOS: Network settings; Linux: `hostname -I`). Example: `192.168.1.25`.
3. On the phone, open `http://192.168.1.25:5173` (replace the example IP with your computer's actual IP; use the exact port printed by Vite).
4. If prompted, allow Python and Node/Vite through the computer's firewall on private networks. Do not expose the development server to public Wi-Fi/the internet.
5. Backend health check from the phone: `http://192.168.1.25:8000/health`.

The frontend now automatically sends API requests to port 8000 on the same host used to open the frontend. This avoids the common mobile error where `localhost` points to the phone itself.

## Languages and alerts

The chat supports English, Hindi and Kannada prompts. Try:
- English: `What are the weather alerts in Mysuru?`
- Hindi: `मैसूर में मौसम की चेतावनी क्या है?`
- Kannada: `ಮೈಸೂರಿನಲ್ಲಿ ಹವಾಮಾನ ಎಚ್ಚರಿಕೆಗಳಿವೆಯೇ?`

The Alerts page supports a searched location. Local forecast-threshold indicators are not official IMD/NDMA warnings; follow official advisories for emergencies.

## Troubleshooting

- **Frontend loads but data says network/backend error:** verify the backend terminal is running and `http://COMPUTER-IP:8000/health` opens on the phone.
- **Phone cannot open the frontend:** verify same Wi-Fi, correct computer IP and Vite port; allow Node/Vite through the private-network firewall.
- **Backend cannot start:** use Python 3.10–3.12 if a dependency does not yet support your installed Python version; reinstall requirements inside the virtual environment.
- **Weather data unavailable:** live feeds require internet access and can occasionally be unavailable. Basic chat/localized fallback behavior does not guarantee live weather retrieval.

## Run locally on one computer

Use `http://localhost:5173` for the frontend and `http://localhost:8000/docs` for backend API documentation.

## Role-aware and multilingual fixes
- Chat location mentions (for example, "weather in Goa") take priority over the dashboard location.
- Farmer, fisherman, and Coast Guard profiles now receive role-specific advisory responses.
- Fisherman/Coast Guard replies include available bulletin wave-height and wind-gust fields. Live tide-gauge values are not fabricated; when unavailable, the app says so.
- Hindi and Kannada coastal alert cards translate headlines, descriptions, fisherman advisories, role guidance, and disclaimer text where supported.
- Chat bulletin titles/snippets are translated for Hindi and Kannada where the translation provider is available.

For safety-critical marine decisions, confirm the latest official IMD/INCOIS and harbour authority bulletins. This app is decision support, not an official warning or dispatch system.
